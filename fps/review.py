"""The review gate (journey map step 5): how we keep a human genuinely in the loop.

Design (from the automation-bias feedback):
  * Plain statements that cite a source need no action; the reviewer can read them beside the source.
  * Every KEY NUMBER must be confirmed one at a time, and only after its source passage has been on
    screen for MIN_DWELL_MS. There is no "approve all".
  * FLAGS (conflict, no source, number not in source, self-reported, missing info, stale contact,
    partner data) are the only things that need an active decision, and each decision is logged.
  * Placeholders can't be waved through: they must be edited or removed.
  * Export stays locked until nothing is open.
"""
from __future__ import annotations

import re
import statistics
import time

from . import config, projects
from . import memory
from .drafting import recheck_claim

NO_OVERRIDE = {"needs_input", "conflict"}       # must be edited or removed
MIN_NOTE = 10


class ReviewError(ValueError):
    pass


def _claim(proj: dict, claim_id: str) -> dict:
    cid = claim_id.split(":")[0]
    d = proj["drafts"].get(cid)
    if not d:
        raise ReviewError("unknown claim")
    for c in d["claims"]:
        if c["id"] == claim_id:
            return c
    raise ReviewError("unknown claim")


def _now() -> float:
    return time.time()


def confirm_number(proj: dict, claim_id: str, raw: str, dwell_ms: int, who: str) -> None:
    c = _claim(proj, claim_id)
    if c["removed"]:
        raise ReviewError("claim was removed")
    n = next((n for n in c["numbers"] if n["raw"] == raw), None)
    if n is None:
        raise ReviewError("unknown number")
    if not n["supported"]:
        raise ReviewError("This number isn't in the cited source. Resolve its flag first.")
    if dwell_ms < config.MIN_DWELL_MS:
        raise ReviewError(f"Look at the highlighted source before confirming (at least {config.MIN_DWELL_MS/1000:.1f}s).")
    n["confirmed"] = {"by": who, "at": _now(), "dwell_ms": int(dwell_ms)}
    memory.record_figures(proj, c, [raw], who)
    proj["review_log"].append({"t": _now(), "who": who, "action": "confirm_number", "claim_id": claim_id,
                               "number": raw, "dwell_ms": int(dwell_ms)})


def confirm_statement(proj: dict, claim_id: str, dwell_ms: int, who: str) -> None:
    """Confirm every key number in ONE statement at once, after its source has been on screen.
    Numbers in a statement come from the same cited passage, so they're checked together, side by side."""
    c = _claim(proj, claim_id)
    if c["removed"]:
        raise ReviewError("statement was removed")
    pending = [n for n in c["numbers"] if not n.get("confirmed")]
    if any(not n["supported"] for n in pending):
        raise ReviewError("A number here isn't in the cited source. Resolve its flag first.")
    if not pending:
        return
    need = config.MIN_DWELL_MS + 300 * (len(pending) - 1)
    if dwell_ms < need:
        raise ReviewError(f"Compare each highlighted number with the source first (at least {need/1000:.1f}s).")
    for n in pending:
        n["confirmed"] = {"by": who, "at": _now(), "dwell_ms": int(dwell_ms), "with": len(pending)}
    memory.record_figures(proj, c, [n["raw"] for n in pending], who)
    proj["review_log"].append({"t": _now(), "who": who, "action": "confirm_number", "claim_id": claim_id,
                               "numbers": [n["raw"] for n in pending], "dwell_ms": int(dwell_ms)})


def resolve_flag(proj: dict, claim_id: str, flag_index: int, action: str, who: str,
                 note: str = "", new_text: str | None = None) -> None:
    c = _claim(proj, claim_id)
    if flag_index < 0 or flag_index >= len(c["flags"]):
        raise ReviewError("unknown flag")
    f = c["flags"][flag_index]
    note = (note or "").strip()
    if action == "remove":
        c["removed"] = True
        for fl in c["flags"]:
            fl.setdefault("resolved", {"action": "removed", "by": who, "at": _now(), "note": note})
    elif action == "edit":
        edit_claim(proj, claim_id, new_text or "", note, who)
        return
    elif action == "override":
        if f["type"] in NO_OVERRIDE:
            raise ReviewError("This flag has to be fixed (edit) or the statement removed.")
        if len(note) < MIN_NOTE:
            raise ReviewError(f"Explain the basis for keeping it (at least {MIN_NOTE} characters).")
        f["resolved"] = {"action": "override", "by": who, "at": _now(), "note": note}
        # Keeping an unsourced statement with a written reason also attests its figures. (Without this
        # they stay "pending" forever with nothing on screen to act on.)
        if f["type"] in ("number_not_in_source", "unsourced"):
            for n in c["numbers"]:
                if not n["supported"]:
                    n["confirmed"] = {"by": who, "at": _now(), "dwell_ms": None, "attested": note}
    else:
        raise ReviewError("unknown action")
    proj["review_log"].append({"t": _now(), "who": who, "action": f"flag_{action}", "claim_id": claim_id,
                               "flag": f["type"], "note": note})


def edit_claim(proj: dict, claim_id: str, new_text: str, note: str, who: str) -> None:
    """Replace a statement's text, then re-run every check against its original citations.
    A basis note (>= MIN_NOTE chars) attests to new facts the reviewer typed in; without it, any
    number that no longer matches the source stays flagged."""
    c = _claim(proj, claim_id)
    note = (note or "").strip()
    if not new_text.strip():
        raise ReviewError("Provide the corrected text, or remove the statement instead.")
    trailing = c["text"][len(c["text"].rstrip()):]
    c["text_original"] = c.get("text_original", c["text"])
    c["text"] = new_text.strip() + (trailing or " ")
    c["edited_by"] = who
    if c.get("structure"):  # a heading or label rewritten into a statement is checked like any other
        c["structure"], c["status"] = False, "open"
    c["flags"] = [f for f in c["flags"] if f.get("resolved")]  # old open flags are re-derived below
    if c.pop("carried", None):  # a carried confirmation was for the old wording: the new text is checked fresh
        for n in c["numbers"]:
            if (n.get("confirmed") or {}).get("carried"):
                n["confirmed"] = None
    recheck_claim(c)
    for fl in c["flags"]:
        if fl.get("resolved"):
            continue
        if fl["type"] in ("unsourced", "number_not_in_source", "self_reported") and len(note) >= MIN_NOTE:
            fl["resolved"] = {"action": "attested", "by": who, "at": _now(), "note": note}
    if len(note) >= MIN_NOTE:
        for n in c["numbers"]:
            if not n["supported"]:
                n["confirmed"] = {"by": who, "at": _now(), "dwell_ms": None, "attested": note}
    proj["review_log"].append({"t": _now(), "who": who, "action": "edit", "claim_id": claim_id, "note": note,
                               "before": c["text_original"], "after": c["text"]})
    still_open = [f["type"] for f in c["flags"] if not f.get("resolved")]
    if still_open and len(note) < MIN_NOTE and any(t in ("unsourced", "number_not_in_source") for t in still_open):
        # Saved, but tell the reviewer why it's still flagged.
        raise ReviewError("Saved. The new text doesn't match its source, so add the basis for it (who confirmed it, and how).")


def remove_claim(proj: dict, claim_id: str, who: str, note: str = "") -> None:
    """Cut one statement from a reference (e.g. to get it onto one page). Logged like any other decision."""
    c = _claim(proj, claim_id)
    if c["structure"]:
        raise ReviewError("Headings and labels stay; cut the statement under them instead.")
    c["removed"] = True
    for fl in c["flags"]:
        fl.setdefault("resolved", {"action": "removed", "by": who, "at": _now(), "note": (note or "").strip()})
    proj["review_log"].append({"t": _now(), "who": who, "action": "remove_statement", "claim_id": claim_id,
                               "note": (note or "").strip(), "before": c["text"]})


def recheck_carried(proj: dict, claim_id: str, who: str) -> None:
    """Send a carried-over statement back for a fresh human check (and forget the old confirmation)."""
    c = _claim(proj, claim_id)
    if not c.get("carried"):
        raise ReviewError("This statement wasn't carried over.")
    memory.forget_figures(proj, c)
    for n in c["numbers"]:
        if (n.get("confirmed") or {}).get("carried"):
            n["confirmed"] = None
    c.pop("carried", None)
    proj["review_log"].append({"t": _now(), "who": who, "action": "recheck_carried", "claim_id": claim_id})


def resolve_contract_flag(proj: dict, flag_id: str, action: str, who: str, note: str = "") -> None:
    cid = flag_id.split(":")[0]
    d = proj["drafts"].get(cid)
    if not d:
        raise ReviewError("unknown flag")
    f = next((x for x in d["contract_flags"] if x["id"] == flag_id), None)
    if not f and action != "drop_contract":
        raise ReviewError("unknown flag")
    note = (note or "").strip()
    if action == "acknowledge":
        if f["severity"] == "blocking" and len(note) < MIN_NOTE:
            raise ReviewError(f"Say what was done about it (at least {MIN_NOTE} characters).")
        f["resolved"] = {"action": "acknowledged", "by": who, "at": _now(), "note": note}
        if note:
            memory.record_issue_decision(proj, cid, f, note, who)
    elif action == "wait":
        if len(note) < MIN_NOTE:
            raise ReviewError("Say who you're waiting on and for what (at least 10 characters).")
        f["waiting"] = {"by": who, "at": _now(), "note": note}  # still blocks export until resolved
    elif action == "drop_contract":
        proj["drafts"].pop(cid)
        proj["draft_order"] = [x for x in proj.get("draft_order", []) if x != cid]
        proj["selection"] = [x for x in proj.get("selection", []) if x != cid]
    else:
        raise ReviewError("unknown action")
    proj["review_log"].append({"t": _now(), "who": who, "action": f"contract_flag_{action}", "flag_id": flag_id,
                               "note": note})


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}")
# Measured on the exported Word file (11 pt, 1-inch margins, field lines and headings): about 390 words fill
# the page; a 468-word reference ran 8 lines onto a second page. Matches the drafting prompt's 400-word cap.
WORDS_PER_PAGE = 400


def final_text(d: dict) -> str:
    return "".join(c["text"] for c in d["claims"] if not c["removed"])


def _rfp_wants_email(req: dict) -> bool:
    return any(re.search(r"e-?mail", f or "", re.I) for f in (req.get("required_fields") or []))


def _rfp_page_limit(req: dict) -> bool:
    """True if the RFP limits the length of each reference. 'No limit' / 'not specified' means no length check."""
    lim = (req.get("page_limit_per_reference") or "").strip().lower()
    return bool(lim) and not re.search(r"\bno\b|none|not (?:specified|stated|limited)|n/?a|unlimited|excluded", lim)


def required_checks(proj: dict, d: dict) -> list[dict]:
    """RFP-required content (Section L) that must be present before export, per reference."""
    out = []
    req = proj.get("requirements") or {}
    text = final_text(d)
    want_email = _rfp_wants_email(req) or not req
    if not PHONE.search(text) or (want_email and not EMAIL.search(text)):
        out.append({"contract_id": d["contract_id"], "type": "required_poc",
                    "text": "The RFP requires a current point of contact for every reference (name, title, "
                            + ("email, " if want_email else "") + "phone)."})
    if _rfp_page_limit(req) or not req:
        words = len(re.findall(r"[A-Za-z0-9$%][\w$%.,/-]*", re.sub(r"[#*|]", " ", text)))
        limit = proj.get("words_per_reference") or WORDS_PER_PAGE
        if words > limit and not d.get("length_ack"):
            out.append({"contract_id": d["contract_id"], "type": "too_long", "words": words, "limit": limit,
                        "text": f"About {words} words; one page holds roughly {limit}. Pages over the limit aren't evaluated."})
    return out


def set_contact(proj: dict, cid: str, contact: str, note: str, who: str, _remember: bool = True) -> None:
    """Insert a human-supplied point of contact. Replaces any open contact placeholder in that reference."""
    d = proj["drafts"].get(cid)
    if not d:
        raise ReviewError("unknown reference")
    contact, note = (contact or "").strip(), (note or "").strip()
    want_email = _rfp_wants_email(proj.get("requirements") or {}) or not proj.get("requirements")
    if not PHONE.search(contact) or (want_email and not EMAIL.search(contact)):
        raise ReviewError("Include the contact's name, title, " + ("email " if want_email else "") + "and phone.")
    if len(note) < MIN_NOTE:
        raise ReviewError("Say how you confirmed this contact (who, when).")
    claims = d["claims"]
    at = next((i for i, c in enumerate(claims) if c["structure"] and "point of contact" in c["text"].lower()), None)
    for c in claims:  # retire the placeholder(s) about a contact
        if not c["removed"] and any(f["type"] == "needs_input" and re.search(r"contact|COR|reference", f["text"], re.I)
                                    for f in c["flags"]):
            c["removed"] = True
            for f in c["flags"]:
                f.setdefault("resolved", {"action": "replaced", "by": who, "at": _now(), "note": "Contact supplied by reviewer"})
    new = {"id": f"{cid}:poc{int(_now())}", "contract_id": cid, "text": contact + " ", "citations": [], "structure": False,
           "flags": [], "numbers": [], "status": "open", "removed": False,
           "attested": {"by": who, "at": _now(), "note": note}}
    if at is None:
        label = {"id": f"{cid}:poclabel", "contract_id": cid, "text": "\n**Point of contact:** ", "citations": [],
                 "structure": True, "flags": [], "numbers": [], "status": "n/a", "removed": False}
        pos = next((i for i, c in enumerate(claims) if c["structure"] and c["text"].lstrip().startswith("####")), len(claims))
        claims[pos:pos] = [label, new]
    else:
        claims.insert(at + 1, new)
    for f in d["contract_flags"]:  # the stale-contact record issue is now handled
        if f["type"] == "stale_reference" and not f.get("resolved"):
            f["resolved"] = {"action": "contact_replaced", "by": who, "at": _now(), "note": note}
    proj["review_log"].append({"t": _now(), "who": who, "action": "set_contact", "contract_id": cid, "note": note})
    if _remember:
        memory.record_contact(proj, cid, contact, note, who)


def ack_length(proj: dict, cid: str, note: str, who: str) -> None:
    d = proj["drafts"].get(cid)
    if not d:
        raise ReviewError("unknown reference")
    if len((note or "").strip()) < MIN_NOTE:
        raise ReviewError("Say how you checked it fits (e.g. 'Fits on one page in Word with the RFP's margins').")
    d["length_ack"] = {"by": who, "at": _now(), "note": note.strip()}
    proj["review_log"].append({"t": _now(), "who": who, "action": "ack_length", "contract_id": cid, "note": note})


def gate(proj: dict) -> dict:
    """What still blocks export. The UI renders this as the review checklist."""
    numbers_pending, flags_open, contract_flags_open, statements, required_open = [], [], [], 0, []
    for cid in proj.get("draft_order", []):
        d = proj["drafts"].get(cid)
        if not d:
            continue
        for f in d["contract_flags"]:
            if not f.get("resolved"):
                contract_flags_open.append({"id": f["id"], "type": f["type"], "severity": f["severity"], "text": f["text"],
                                            "waiting": f.get("waiting")})
        required_open += required_checks(proj, d)
        for c in d["claims"]:
            if c["structure"] or c["removed"]:
                continue
            statements += 1
            for i, f in enumerate(c["flags"]):
                if not f.get("resolved"):
                    flags_open.append({"claim_id": c["id"], "flag_index": i, "type": f["type"], "text": f["text"]})
            for n in c["numbers"]:
                if not n.get("confirmed"):
                    numbers_pending.append({"claim_id": c["id"], "raw": n["raw"], "supported": n["supported"]})
    dwell = [e["dwell_ms"] for e in proj.get("review_log", []) if e.get("action") == "confirm_number" and e.get("dwell_ms")]
    stats = {"confirmations": len(dwell),
             "median_seconds": round(statistics.median(dwell) / 1000, 1) if dwell else None,
             "fast_confirmations": sum(1 for x in dwell if x < 2500)}
    ready = (not numbers_pending and not flags_open and not contract_flags_open and not required_open
             and bool(proj.get("draft_order")))
    checklist = proj.get("checklist") or {}
    return {"ready": ready, "statements": statements, "numbers_pending": numbers_pending, "flags_open": flags_open,
            "contract_flags_open": contract_flags_open, "required_open": required_open, "review_stats": stats,
            "human_checklist_done": bool(checklist) and all(checklist.get(k) for k in ("refs", "consent", "sign"))}


def mark_stage(proj: dict) -> None:
    g = gate(proj)
    proj["stage"] = "export" if g["ready"] else "review"
    if g["ready"] and not any(a.get("text", "").startswith("Review complete") for a in proj["activity"]):
        projects.log(proj, "human", "Review complete: every key number confirmed and every flag resolved.")
