"""Tenant-scoped document storage.

Isolation rule: every read goes through a TenantStore bound to ONE tenant id, and every path is
resolved and checked to sit inside that tenant's folder. There is no API that reads across tenants.
In production this maps to a separate bucket, search index and encryption key per customer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import config

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,80}$")


class IsolationError(PermissionError):
    pass


@dataclass
class Doc:
    doc_id: str          # "<contract_id>/<filename>"
    contract_id: str
    filename: str
    kind: str            # contract | status_report | cpars | prior_proposal | notes | other
    text: str

    @property
    def title(self) -> str:
        return self.doc_id


@dataclass
class Contract:
    contract_id: str
    docs: list[Doc] = field(default_factory=list)

    def doc(self, filename: str) -> Doc | None:
        return next((d for d in self.docs if d.filename == filename), None)


def _kind(filename: str) -> str:
    f = filename.lower()
    if f.startswith("contract"):
        return "contract"
    if f.startswith("status_report"):
        return "status_report"
    if f.startswith("cpars"):
        return "cpars"
    if f.startswith("prior_proposal"):
        return "prior_proposal"
    if f.startswith("notes"):
        return "notes"
    return "other"


def clean_text(raw: str) -> str:
    """Drop the synthetic-data banner line so it never shows up in citations."""
    lines = raw.splitlines()
    while lines and (lines[0].startswith(config.SYNTHETIC_BANNER) or not lines[0].strip()):
        lines.pop(0)
    return "\n".join(lines).strip() + "\n"


def check_id(value: str, what: str = "id") -> str:
    if not _ID_RE.match(value or ""):
        raise IsolationError(f"invalid {what}: {value!r}")
    return value


def list_tenants() -> list[dict]:
    out = []
    if not config.TENANTS_DIR.exists():
        return out
    for p in sorted(config.TENANTS_DIR.iterdir()):
        if p.is_dir() and _ID_RE.match(p.name):
            company = p / "company.md"
            name = p.name
            if company.exists():
                for line in clean_text(company.read_text()).splitlines():
                    if line.startswith("# "):
                        name = line[2:].split(" — ")[0].strip()
                        break
            out.append({"id": p.name, "name": name})
    return out


class TenantStore:
    def __init__(self, tenant_id: str):
        self.tenant_id = check_id(tenant_id, "tenant")
        self.root = (config.TENANTS_DIR / self.tenant_id).resolve()
        if not self.root.is_dir():
            raise IsolationError(f"unknown tenant {tenant_id!r}")

    # -- path guard -------------------------------------------------------
    def _safe(self, *parts: str) -> Path:
        p = self.root.joinpath(*parts).resolve()
        if p != self.root and self.root not in p.parents:
            raise IsolationError("path escapes tenant boundary")
        return p

    # -- reads ------------------------------------------------------------
    def company_profile(self) -> str:
        p = self._safe("company.md")
        return clean_text(p.read_text()) if p.exists() else ""

    def contract_ids(self) -> list[str]:
        base = self._safe("contracts")
        if not base.exists():
            return []
        return sorted(p.name for p in base.iterdir() if p.is_dir() and _ID_RE.match(p.name))

    def contract(self, contract_id: str) -> Contract:
        check_id(contract_id, "contract")
        folder = self._safe("contracts", contract_id)
        if not folder.is_dir():
            raise KeyError(contract_id)
        docs = []
        for f in sorted(folder.iterdir()):
            if f.is_file() and f.suffix.lower() in {".md", ".txt"}:
                docs.append(Doc(
                    doc_id=f"{contract_id}/{f.name}",
                    contract_id=contract_id,
                    filename=f.name,
                    kind=_kind(f.name),
                    text=clean_text(f.read_text(encoding="utf-8")),
                ))
        # Contract record first, then CPARS, then status reports, notes, prior proposals last.
        order = {"contract": 0, "cpars": 1, "status_report": 2, "notes": 3, "other": 4, "prior_proposal": 5}
        docs.sort(key=lambda d: (order.get(d.kind, 9), d.filename))
        return Contract(contract_id, docs)

    def contracts(self) -> list[Contract]:
        return [self.contract(cid) for cid in self.contract_ids()]

    def doc(self, contract_id: str, filename: str) -> Doc:
        check_id(contract_id, "contract")
        if "/" in filename or "\\" in filename or filename.startswith("."):
            raise IsolationError("bad filename")
        c = self.contract(contract_id)
        d = c.doc(filename)
        if d is None:
            raise KeyError(filename)
        return d


def list_rfps() -> list[dict]:
    out = []
    if config.RFPS_DIR.exists():
        for p in sorted(config.RFPS_DIR.glob("*.md")):
            text = clean_text(p.read_text())
            title = next((l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")), p.stem)
            out.append({"id": p.stem, "title": title})
    return out


def read_rfp(rfp_id: str) -> str:
    if not re.match(r"^[A-Za-z0-9_\-\.]{1,100}$", rfp_id) or ".." in rfp_id:
        raise IsolationError("bad rfp id")
    p = (config.RFPS_DIR / f"{rfp_id}.md").resolve()
    if config.RFPS_DIR.resolve() not in p.parents:
        raise IsolationError("bad rfp path")
    return clean_text(p.read_text())
