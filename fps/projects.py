"""A 'project' is one past performance volume for one RFP, owned by one tenant. Stored as JSON."""
from __future__ import annotations

import json
import secrets
import threading
import time

from . import config
from .store import IsolationError, check_id

_lock = threading.Lock()


def _dir(tenant_id: str):
    return config.STATE_DIR / check_id(tenant_id, "tenant") / "projects"


def create(tenant_id: str, rfp_id: str, rfp_text: str) -> dict:
    pid = "p" + secrets.token_hex(4)
    proj = {"id": pid, "tenant_id": tenant_id, "rfp_id": rfp_id, "rfp_text": rfp_text,
            "created": time.time(), "stage": "intake", "requirements": None, "ranking": None,
            "selection": [], "excluded": {}, "drafts": {}, "review_log": [], "activity": []}
    save(proj)
    return proj


def save(proj: dict) -> None:
    d = _dir(proj["tenant_id"])
    d.mkdir(parents=True, exist_ok=True)
    with _lock:
        tmp = d / f"{proj['id']}.json.tmp"
        tmp.write_text(json.dumps(proj, indent=2))
        tmp.replace(d / f"{proj['id']}.json")


def load(tenant_id: str, project_id: str) -> dict:
    check_id(project_id, "project")
    p = _dir(tenant_id) / f"{project_id}.json"
    if not p.exists():
        # Same error whether the project doesn't exist or belongs to another tenant.
        raise KeyError(project_id)
    proj = json.loads(p.read_text())
    if proj.get("tenant_id") != tenant_id:
        raise IsolationError("project belongs to another tenant")
    return proj


def list_for(tenant_id: str) -> list[dict]:
    d = _dir(tenant_id)
    out = []
    if d.exists():
        for p in sorted(d.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            j = json.loads(p.read_text())
            out.append({"id": j["id"], "rfp_id": j["rfp_id"], "stage": j.get("stage"), "created": j.get("created"),
                        "title": (j.get("requirements") or {}).get("title") or j["rfp_id"]})
    return out


def log(proj: dict, actor: str, text: str, **extra) -> None:
    proj.setdefault("activity", []).append({"t": time.time(), "actor": actor, "text": text, **extra})
