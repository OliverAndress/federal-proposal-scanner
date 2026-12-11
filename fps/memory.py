"""Review memory: how the agent gets more efficient with use, without lowering the bar.

Every human decision made in a review is remembered for that company (never across companies):
  * a confirmed figure: (contract, figure, source document, fingerprint of that document's text)
  * a point of contact a reviewer supplied, with how it was confirmed
  * a written decision on a record issue ("Called the PM; record updated")

When a later volume reuses the same figure from the same source document, and that document is
unchanged since the confirmation, the figure arrives already confirmed, labeled with who confirmed it,
when, and for which RFP. If the document changed, or the figure is new, it is checked fresh. Carried
contacts expire after 90 days. A reviewer can send any carried item back for a fresh check.

A confirmation is about what a figure MEANS, not only that it appears in the file. So a figure carries
only when the words around it are the ones a person confirmed before ("Schedule: Very Good" does not
carry to "Quality: Very Good"; "7,500 users" does not carry to "7,500 tickets"), and only against a cited
passage that actually contains it.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time

from . import config
from .grounding import number_supported
from .store import TenantStore, check_id

CONTACT_MAX_AGE_DAYS = 90
_lock = threading.Lock()


def _path(tenant_id: str):
    return config.STATE_DIR / check_id(tenant_id, "tenant") / "review_memory.json"


def _load(tenant_id: str) -> dict:
    p = _path(tenant_id)
    if p.exists():
        return json.loads(p.read_text())
    return {"figures": {}, "contacts": {}, "issues": {}}


def _save(tenant_id: str, mem: dict) -> None:
    p = _path(tenant_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(mem, indent=2))
        tmp.replace(p)


def doc_fingerprint(store: TenantStore, doc_id: str) -> str | None:
    try:
        cid, fname = doc_id.split("/", 1)
        return hashlib.sha256(store.doc(cid, fname).text.encode()).hexdigest()[:20]
    except Exception:
        return None


def _fig_key(cid: str, raw: str, doc_id: str, fp: str) -> str:
    return f"{cid}|{raw.strip()}|{doc_id}|{fp}"


def _contract_fp(store: TenantStore, cid: str) -> str | None:
    """Fingerprint of every document on a contract: a record-issue decision is about the record as a whole."""
    try:
        h = hashlib.sha256()
        for d in store.contract(cid).docs:
            h.update(d.doc_id.encode() + b"\0" + d.text.encode() + b"\0")
        return h.hexdigest()[:20]
    except Exception:
        return None


def _backs(n: dict, ct: dict) -> bool:
    """True if this cited passage itself contains the figure (a statement can cite several passages)."""
    t = ct.get("cited_text") or ""
    if n.get("kind") == "rating" or n.get("value") is None:
        return bool(re.search(rf"\b{re.escape(n['raw'])}\b", t))
    return number_supported(n, t)


_FIG = "\x00"
CONTEXT_WORDS = (2, 2)  # words before / after a figure that must match the wording a person confirmed


def _tokens(claims: list[dict], claim: dict, raw: str) -> list[str]:
    """The statement as words, with each occurrence of the figure marked. Includes the text that leads into
    it on the same line (a label like "**Total value:**"), because a bare "$18.4M" means nothing alone."""
    before = ""
    for c in claims:
        if c is claim or c.get("id") == claim.get("id"):
            break
        if not c.get("removed"):
            before += c["text"]
    text = before.rsplit("\n", 1)[-1] + claim["text"]
    text = re.sub(rf"(?<![\w.$]){re.escape(raw)}(?!\w)", f" {_FIG} ", text)
    return re.findall(rf"{_FIG}|\w+", text.lower())


def _windows(tokens: list[str]) -> list[str]:
    """Two words either side of every occurrence of the figure. None if any occurrence has under two words
    of context (nothing to tell what the figure means)."""
    out = []
    for i, t in enumerate(tokens):
        if t == _FIG:
            w = tokens[max(0, i - CONTEXT_WORDS[0]):i + 1 + CONTEXT_WORDS[1]]
            if len(w) < 3:
                return []
            out.append(" ".join(w))
    return out


def _seen_hit(entry: dict | None, windows: list[str]) -> dict | None:
    """The earlier confirmation that covers every occurrence of the figure in this statement, if any."""
    if not entry or not windows:
        return None
    hits = []
    for w in windows:
        h = next((v for ctx, v in (entry.get("seen") or {}).items() if f" {w} " in f" {ctx} "), None)
        if not h:
            return None
        hits.append(h)
    return min(hits, key=lambda h: h["at"])


def _label(proj: dict) -> str:
    req = proj.get("requirements") or {}
    return req.get("solicitation_number") or proj.get("rfp_id") or proj.get("id")


def _issue_key(cid: str, itype: str, text: str) -> str:
    return f"{cid}|{itype}|{hashlib.sha256((text or '').strip().lower().encode()).hexdigest()[:16]}"


# -- recording human decisions ----------------------------------------------------------------
def record_figures(proj: dict, claim: dict, raws: list[str], who: str) -> None:
    """Remember figures a person just confirmed, tied to the exact source documents they were checked against."""
    if not proj.get("tenant_id"):
        return
    if not raws or claim.get("attested"):
        return
    store = TenantStore(proj["tenant_id"])
    mem = _load(store.tenant_id)
    claims = ((proj.get("drafts") or {}).get(claim["contract_id"]) or {}).get("claims") or [claim]
    for n in claim.get("numbers", []):
        if n["raw"] not in raws:
            continue
        ctx = " ".join(_tokens(claims, claim, n["raw"]))
        for ct in claim.get("citations", []):
            doc_id = ct.get("doc_id") or ""  # the reviewer checked the statement against these passages
            fp = doc_fingerprint(store, doc_id) if _backs(n, ct) else None
            if not fp:
                continue
            key = _fig_key(claim["contract_id"], n["raw"], doc_id, fp)
            now = {"by": who, "at": time.time(), "rfp": _label(proj)}
            seen = dict(list(((mem["figures"].get(key) or {}).get("seen") or {}).items())[-19:])
            seen[ctx] = now  # the wording this figure was confirmed in
            mem["figures"][key] = {**now, "project_id": proj["id"], "statement": claim["text"][:200], "seen": seen}
    _save(store.tenant_id, mem)


def record_contact(proj: dict, cid: str, contact: str, note: str, who: str) -> None:
    if not proj.get("tenant_id"):
        return
    mem = _load(proj["tenant_id"])
    mem["contacts"][cid] = {"contact": contact, "note": note, "by": who, "at": time.time(), "rfp": _label(proj)}
    _save(proj["tenant_id"], mem)


def record_issue_decision(proj: dict, cid: str, flag: dict, note: str, who: str) -> None:
    if not proj.get("tenant_id"):
        return
    mem = _load(proj["tenant_id"])
    mem["issues"][_issue_key(cid, flag["type"], flag["text"])] = {"note": note, "by": who, "at": time.time(), "rfp": _label(proj),
                                                                 "fp": _contract_fp(TenantStore(proj["tenant_id"]), cid)}
    _save(proj["tenant_id"], mem)


def forget_figures(proj: dict, claim: dict) -> None:
    """A reviewer sent carried figures back for a fresh check: drop those memories so they aren't reused."""
    if not proj.get("tenant_id"):
        return
    store = TenantStore(proj["tenant_id"])
    mem = _load(store.tenant_id)
    for n in claim.get("numbers", []):
        for ct in claim.get("citations", []):
            fp = doc_fingerprint(store, ct.get("doc_id") or "")
            if fp:
                mem["figures"].pop(_fig_key(claim["contract_id"], n["raw"], ct.get("doc_id") or "", fp), None)
    _save(store.tenant_id, mem)


# -- applying memory to a new draft -------------------------------------------------------------
def apply(store: TenantStore, proj: dict, draft: dict) -> dict:
    """Carry earlier human decisions into a new draft. Returns counts for the activity log."""
    mem = _load(store.tenant_id)
    cid = draft["contract_id"]
    counts = {"checks": 0, "figures": 0, "issues": 0, "contacts": 0}
    fps: dict[str, str | None] = {}
    for c in draft["claims"]:
        if c["structure"] or c["removed"] or not c["numbers"]:
            continue
        if any(not n["supported"] for n in c["numbers"]) or any(not f.get("resolved") for f in c["flags"]):
            continue  # anything flagged gets a fresh human decision
        hits = []
        for n in c["numbers"]:
            hit = None
            windows = _windows(_tokens(draft["claims"], c, n["raw"]))
            for ct in c["citations"]:
                doc_id = ct.get("doc_id") or ""
                if not _backs(n, ct):
                    continue
                if doc_id not in fps:
                    fps[doc_id] = doc_fingerprint(store, doc_id)
                if fps[doc_id]:  # same figure, same unchanged file, and the same words around the figure
                    hit = _seen_hit(mem["figures"].get(_fig_key(cid, n["raw"], doc_id, fps[doc_id])), windows)
                if hit:
                    break
            hits.append(hit)
        if all(hits):  # carry only when every figure in the statement was confirmed before
            for n, h in zip(c["numbers"], hits):
                n["confirmed"] = {"by": h["by"], "at": h["at"], "dwell_ms": None, "carried": True, "rfp": h["rfp"]}
            first = min(hits, key=lambda h: h["at"])
            c["carried"] = {"by": first["by"], "at": first["at"], "rfp": first["rfp"]}
            counts["checks"] += 1
            counts["figures"] += len(hits)

    for f in draft["contract_flags"]:
        if f.get("resolved"):
            continue
        h = mem["issues"].get(_issue_key(cid, f["type"], f["text"]))
        if h and h.get("fp") and h["fp"] == _contract_fp(store, cid):  # only while the contract's files are unchanged
            f["resolved"] = {"action": "acknowledged", "by": h["by"], "at": h["at"], "note": h["note"],
                             "carried": True, "rfp": h["rfp"]}
            counts["issues"] += 1

    contact = mem["contacts"].get(cid)
    if contact and (time.time() - contact["at"]) < CONTACT_MAX_AGE_DAYS * 86400:
        from .review import ReviewError, required_checks, set_contact
        if any(r["type"] == "required_poc" for r in required_checks(proj, draft)):
            try:
                set_contact(proj, cid, contact["contact"],
                            f"Reused from {contact['rfp']}: {contact['note']}", contact["by"], _remember=False)
            except ReviewError:  # e.g. this RFP wants an email and the remembered contact has none: ask again
                contact = None
            for c in draft["claims"] if contact else []:
                if c.get("attested") and c["text"].strip() == contact["contact"].strip():
                    c["attested"]["carried"] = True
                    c["attested"]["rfp"] = contact["rfp"]
            counts["contacts"] += 1 if contact else 0
    draft["carried_over"] = counts
    return counts


def summary(tenant_id: str) -> dict:
    mem = _load(tenant_id)
    return {"figures": len(mem["figures"]), "contacts": len(mem["contacts"]), "issues": len(mem["issues"])}
