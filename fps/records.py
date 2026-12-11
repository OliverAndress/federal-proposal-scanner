"""Between bids: turn a folder of raw contract documents into a structured, checked contract record.

One Claude call per contract extracts fields + metrics (each with a verbatim quote) and lists problems
it noticed. Then deterministic code re-checks everything it can without the model:
  - every quote must exist in the document it names (else the fact is "unverified")
  - no CPARS file -> missing_cpars
  - the same metric with different values in different documents -> conflict
  - period of performance outside the default 5-year window -> stale_record
The result is cached per contract and keyed by a hash of its documents, so edits trigger a re-scan.
"""
from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from . import config, llm
from .grounding import norm, quote_in_doc
from .store import Contract, TenantStore

ISSUE_TYPES = ["conflict", "stale_reference", "partner_data", "unsupported_claim", "missing_cpars",
               "interim_cpars_only", "marginal_rating", "scope_caveat", "other"]

SEVERITY = {  # blocking = must be resolved by a person before that contract can be exported
    "conflict": "blocking", "stale_reference": "blocking", "partner_data": "blocking",
    "unsupported_claim": "blocking", "unverified_fact": "blocking",
    "missing_cpars": "warning", "interim_cpars_only": "info", "scope_caveat": "warning", "marginal_rating": "warning", "stale_record": "warning", "other": "warning",
}

RECORD_TOOL = {
    "name": "save_contract_record",
    "description": "Save the structured past-performance record for ONE contract.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Short descriptive title of the work"},
            "contract_number": {"type": "string"},
            "customer_agency": {"type": "string"},
            "contract_type": {"type": "string"},
            "role": {"type": "string", "enum": ["prime", "subcontractor", "unknown"]},
            "prime_contractor": {"type": "string", "description": "Name of prime if role is subcontractor, else empty"},
            "total_value_usd": {"type": "number"},
            "annual_value_usd": {"type": "number"},
            "pop_start": {"type": "string", "description": "YYYY-MM-DD"},
            "pop_end": {"type": "string", "description": "YYYY-MM-DD"},
            "status": {"type": "string", "enum": ["ongoing", "completed", "unknown"]},
            "scope_summary": {"type": "string", "description": "2-3 sentences, plain language"},
            "scope_tags": {"type": "array", "items": {"type": "string"},
                           "description": "Short tags e.g. 'service desk', 'AWS GovCloud', 'ITIL', 'FedRAMP', 'SOC', 'ERP development'"},
            "users_supported": {"type": "number", "description": "Number of end users supported, 0 if not stated"},
            "reference_contact": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "title": {"type": "string"},
                               "email": {"type": "string"}, "phone": {"type": "string"},
                               "source_doc": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["name", "source_doc", "quote"],
            },
            "cpars": {
                "type": "array",
                "items": {"type": "object", "properties": {
                    "period": {"type": "string"},
                    "ratings": {"type": "object", "additionalProperties": {"type": "string"},
                                "description": "area -> rating, e.g. {'Quality': 'Very Good'}"},
                    "recommendation": {"type": "string"},
                    "source_doc": {"type": "string"}}, "required": ["ratings", "source_doc"]},
            },
            "metrics": {
                "type": "array",
                "description": "Every quantitative performance result stated in ANY document, one entry per document it appears in.",
                "items": {"type": "object", "properties": {
                    "name": {"type": "string", "description": "Canonical lower-case metric name, e.g. 'platform availability', 'first contact resolution', 'csat', 'sla attainment', 'mean time to detect'"},
                    "value": {"type": "string", "description": "As written, e.g. '99.95%'"},
                    "as_of": {"type": "string"},
                    "source_doc": {"type": "string", "description": "Exact document title it came from"},
                    "quote": {"type": "string", "description": "Verbatim snippet (<= 25 words) from source_doc containing the value"}},
                    "required": ["name", "value", "source_doc", "quote"]},
            },
            "issues": {
                "type": "array",
                "description": "Problems a proposal manager must know before citing this contract.",
                "items": {"type": "object", "properties": {
                    "type": {"type": "string", "enum": ISSUE_TYPES},
                    "description": {"type": "string", "description": "One or two plain sentences"},
                    "evidence": {"type": "array", "items": {"type": "object", "properties": {
                        "source_doc": {"type": "string"}, "quote": {"type": "string"}},
                        "required": ["source_doc", "quote"]}}},
                    "required": ["type", "description", "evidence"]},
            },
        },
        "required": ["title", "contract_number", "customer_agency", "role", "total_value_usd", "pop_start",
                     "pop_end", "scope_summary", "scope_tags", "reference_contact", "cpars", "metrics", "issues"],
    },
}

SYSTEM = """[TASK:extract_record]
You maintain past-performance records for a federal contractor. You will receive every document on file
for ONE contract. Extract a structured record by calling save_contract_record.

Rules:
- Only use facts stated in the documents. Never estimate or fill in. Use 0 or "" when a value is absent.
- Every metric and contact needs a VERBATIM quote copied character-for-character from the named document.
- List each metric once per document it appears in (so disagreements between documents are visible).
  Metrics are ACHIEVED RESULTS only. Do not list SLA targets or contract requirements as metrics.
  Use the same canonical name for the same measure in every document.
- Report issues a careful proposal manager would want flagged:
  * conflict: the same metric has different values in different documents (quote both).
  * stale_reference: the listed point of contact has left, retired, or their contact info is known bad.
  * partner_data: information owned by a teaming partner/prime that lacks written consent for proposal use.
  * unsupported_claim: a claim (often in a prior proposal write-up) that no primary record (contract,
    status report, CPARS) supports.
  * missing_cpars: no CPARS evaluation is on file.
  * interim_cpars_only: the only CPARS on file is an interim one that doesn't cover recent or final performance.
  * scope_caveat: the work was narrower than it looks (e.g. migration only, no ongoing operations), or a
    stated value is a ceiling rather than work performed.
  * marginal_rating: any CPARS area rated Marginal or Unsatisfactory (never hide these).
- Prefer primary records (contract, CPARS, status reports) over prior proposal write-ups, which are
  marketing text."""


def _docs_hash(c: Contract) -> str:
    h = hashlib.sha256()
    for d in c.docs:
        h.update(d.doc_id.encode())
        h.update(d.text.encode())
    return h.hexdigest()[:16]


def _parse_date(s: str) -> date | None:
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def _metric_value(v: str) -> float | None:
    """The headline number in a metric value. '1 of 1 (100%)' -> 100, '99.95%' -> 99.95, '4.6/5' -> 4.6."""
    pct = re.search(r"(-?\d[\d,]*\.?\d*)\s*%", v or "")
    m = pct or re.search(r"-?\d[\d,]*\.?\d*", v or "")
    if not m:
        return None
    try:
        return float((m.group(1) if pct else m.group(0)).replace(",", ""))
    except ValueError:
        return None


def _as_list(v) -> list:
    """Models sometimes return an array as a JSON string, or a single object instead of a list."""
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return []
    if isinstance(v, dict):
        return [v]
    return list(v) if isinstance(v, (list, tuple)) else []


def _as_number(v) -> float:
    if isinstance(v, bool) or v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v)
    val = _metric_value(s)
    if val is None:
        return 0.0
    m = re.search(r"\d\s*(million|billion|thousand|[mbk])\b", s, re.I)
    scale = {"m": 1e6, "b": 1e9, "t": 1e3, "k": 1e3}[m.group(1)[0].lower()] if m else 1
    return val * scale


def _s(v) -> str:
    return v if isinstance(v, str) else "" if v is None else str(v)


def _sanitize(record: dict) -> dict:
    """Tool inputs aren't schema-enforced, so coerce what the model sent into the shapes the rest of
    the code (and the UI) relies on. Nothing is invented: missing values become "", 0 or []."""
    for k in ("title", "contract_number", "customer_agency", "contract_type", "role", "prime_contractor",
              "pop_start", "pop_end", "status", "scope_summary"):
        record[k] = _s(record.get(k))
    for k in ("total_value_usd", "annual_value_usd", "users_supported"):
        record[k] = _as_number(record.get(k))
    record["scope_tags"] = [_s(t) for t in _as_list(record.get("scope_tags")) if not isinstance(t, (dict, list))]
    rc = record.get("reference_contact")
    record["reference_contact"] = {k: _s(v) for k, v in rc.items()} if isinstance(rc, dict) else {}
    cpars = []
    for c in _as_list(record.get("cpars")):
        if isinstance(c, dict):
            r = c.get("ratings")
            c["ratings"] = {_s(k): _s(v) for k, v in r.items()} if isinstance(r, dict) else {}
            cpars.append(c)
    record["cpars"] = cpars
    metrics = []
    for m in _as_list(record.get("metrics")):
        if isinstance(m, dict):
            for k in ("name", "value", "source_doc", "quote"):
                m[k] = _s(m.get(k))
            metrics.append(m)
    record["metrics"] = metrics
    issues = []
    for i in _as_list(record.get("issues")):
        if isinstance(i, dict):
            i["type"] = _s(i.get("type")) or "other"
            i["description"] = _s(i.get("description"))
            i["evidence"] = [{**e, "source_doc": _s(e.get("source_doc")), "quote": _s(e.get("quote"))}
                             for e in _as_list(i.get("evidence")) if isinstance(e, dict)]
            issues.append(i)
    record["issues"] = issues
    return record


def _verify(record: dict, c: Contract) -> dict:
    """Deterministic checks layered on top of the model's extraction."""
    docs = {d.doc_id: d for d in c.docs}
    by_name = {d.filename: d for d in c.docs}

    def find(doc_title: str):
        return docs.get(doc_title) or by_name.get(doc_title.split("/")[-1] if doc_title else "")

    issues = []
    for iss in record.get("issues", []):
        ev_ok = []
        for ev in iss.get("evidence", []):
            d = find(ev.get("source_doc", ""))
            ev["verified"] = bool(d and quote_in_doc(ev.get("quote", ""), d.text))
            if d:
                ev["source_doc"] = d.doc_id
            ev_ok.append(ev["verified"])
        iss["source"] = "agent"
        iss["evidence_verified"] = any(ev_ok)
        iss["severity"] = SEVERITY.get(iss.get("type"), "warning")
        issues.append(iss)

    # Metrics: verify each quote; unverified numbers can't be used.
    for m in record.get("metrics", []):
        d = find(m.get("source_doc", ""))
        if d:
            m["source_doc"] = d.doc_id
            m["source_kind"] = d.kind
        m["verified"] = bool(d and quote_in_doc(m.get("quote", ""), d.text))
    unverified = [m for m in record.get("metrics", []) if not m["verified"]]
    if unverified:
        issues.append({"type": "unverified_fact", "severity": "blocking", "source": "checker",
                       "description": f"{len(unverified)} extracted number(s) could not be found word-for-word in "
                                      f"their source and will not be used until a person checks them.",
                       "evidence": [{"source_doc": m.get("source_doc", "?"), "quote": m.get("quote", ""),
                                     "verified": False} for m in unverified[:5]]})

    # Contact quote
    rc = record.get("reference_contact") or {}
    d = find(rc.get("source_doc", ""))
    rc["verified"] = bool(d and quote_in_doc(rc.get("quote", ""), d.text))

    # Deterministic check of old proposal claims against primary records. Monthly results legitimately
    # vary, so we don't compare status reports with each other. We only ask: does a figure that an old
    # proposal write-up claims appear anywhere in the primary records (contract, CPARS, status reports)?
    def _already(itype: str, value: str) -> bool:
        for i in issues:
            if i["type"] != itype:
                continue
            blob = i.get("description", "") + " " + " ".join(e.get("quote", "") for e in i.get("evidence", []))
            if value and value in blob:
                return True
        return False

    primary = [m for m in record.get("metrics", []) if m["verified"] and m.get("source_kind") != "prior_proposal"]
    for m in record.get("metrics", []):
        if not m["verified"] or m.get("source_kind") != "prior_proposal":
            continue
        val = _metric_value(m["value"])
        same_name = [p for p in primary if norm(p["name"]) == norm(m["name"])]
        if val is None:
            continue
        # "Above 98%" is a bound, not a point value: it only conflicts if a primary record falls outside it.
        low = (m["value"] or "").lower()
        prim_vals = [v for v in (_metric_value(p["value"]) for p in same_name) if v is not None]
        if re.search(r"above|over|more than|at least|exceed|>|\+", low):
            consistent = all(v >= val for v in prim_vals)
        elif re.search(r"below|under|less than|at most|fewer|<", low):
            consistent = all(v <= val for v in prim_vals)
        else:
            consistent = any(v == val for v in prim_vals)
        if same_name and prim_vals and not consistent:
            if not _already("conflict", m["value"]):
                issues.append({"type": "conflict", "severity": "blocking", "source": "checker",
                               "description": f"An old proposal claims {m['name']} of {m['value']}, but the primary records show "
                                              + ", ".join(sorted({p['value'] for p in same_name})) + ".",
                               "evidence": [{"source_doc": m["source_doc"], "quote": m["quote"], "verified": True}] +
                                           [{"source_doc": p["source_doc"], "quote": p["quote"], "verified": True} for p in same_name[:2]]})
        elif not same_name and not any(m["value"] in d.text for d in c.docs if d.kind != "prior_proposal"):
            if not _already("unsupported_claim", m["value"]) and not _already("conflict", m["value"]):
                issues.append({"type": "unsupported_claim", "severity": "blocking", "source": "checker",
                               "description": f"An old proposal claims {m['name']} of {m['value']}, but no contract record, "
                                              f"status report or CPARS mentions it.",
                               "evidence": [{"source_doc": m["source_doc"], "quote": m["quote"], "verified": True}]})

    # Missing CPARS is a fact about the folder, not a model judgment.
    if not any(d.kind == "cpars" for d in c.docs) and not any(i["type"] == "missing_cpars" for i in issues):
        issues.append({"type": "missing_cpars", "severity": "warning", "source": "checker",
                       "description": "No CPARS evaluation is on file for this contract.", "evidence": []})

    # Default recency window (5 years) for the health view; RFP-specific checks happen at match time.
    end = _parse_date(record.get("pop_end", ""))
    if end and (config.TODAY - end).days > 5 * 365:
        # One problem, one flag: the agent's free-form note about the same end date repeats this check.
        issues = [i for i in issues if not (i["type"] == "other" and end.isoformat() in i.get("description", "")
                                            and re.search(r"recen|years old", i.get("description", "")))]
        issues.append({"type": "stale_record", "severity": "warning", "source": "checker",
                       "description": f"Work ended {end.isoformat()}, more than 5 years ago. Most RFPs will not accept it.",
                       "evidence": []})

    # One problem, one flag: drop an unsupported_claim that's about the same figure as a conflict.
    conflict_figs = set()
    for i in issues:
        if i["type"] == "conflict":
            for ev in i.get("evidence", []):
                conflict_figs |= set(re.findall(r"\d[\d,]*\.?\d*%?", ev.get("quote", "")))
    def _same_as_conflict(i):
        if i["type"] != "unsupported_claim" or not conflict_figs:
            return False
        figs = set()
        for ev in i.get("evidence", []):
            figs |= set(re.findall(r"\d[\d,]*\.?\d*%", ev.get("quote", "")))
        return bool(figs) and figs <= conflict_figs
    issues = [i for i in issues if not _same_as_conflict(i)]
    agent_keys = {(i["type"], ev.get("source_doc")) for i in issues if i.get("source") == "agent" for ev in i.get("evidence", [])}
    issues = [i for i in issues if not (i.get("source") == "checker" and i.get("evidence")
                                         and all((i["type"], ev.get("source_doc")) in agent_keys for ev in i["evidence"]))]

    order = {"blocking": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda i: order.get(i["severity"], 2))
    record["issues"] = issues
    return record


def _health(record: dict) -> str:
    sev = {i["severity"] for i in record.get("issues", []) if i.get("severity") != "info"}
    if "blocking" in sev:
        return "needs_attention"
    if "warning" in sev:
        return "check"
    return "ready"


def extract_record(store: TenantStore, contract_id: str, force: bool = False) -> dict:
    c = store.contract(contract_id)
    h = _docs_hash(c)
    cache = config.STATE_DIR / store.tenant_id / "records" / f"{contract_id}.json"
    if cache.exists() and not force:
        cached = json.loads(cache.read_text())
        if cached.get("_docs_hash") == h:
            return cached

    content = []
    for d in c.docs:
        content.append({"type": "text", "text": f'<document title="{d.doc_id}" kind="{d.kind}">\n{d.text}\n</document>'})
    content.append({"type": "text", "text": f"Today is {config.TODAY.isoformat()}. Extract the record for {contract_id}."})
    record = _sanitize(llm.call_tool(task="extract_record", system=SYSTEM, tool=RECORD_TOOL,
                                     messages=[{"role": "user", "content": content}]))
    record["contract_id"] = contract_id
    record["documents"] = [{"doc_id": d.doc_id, "kind": d.kind} for d in c.docs]
    record = _verify(record, c)
    record["health"] = _health(record)
    record["_docs_hash"] = h
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(record, indent=2))
    return record


def scan_library(store: TenantStore, force: bool = False) -> list[dict]:
    ids = store.contract_ids()
    with ThreadPoolExecutor(max_workers=4) as ex:
        records = list(ex.map(lambda cid: extract_record(store, cid, force), ids))
    return records


def cached_records(store: TenantStore) -> list[dict]:
    out = []
    for cid in store.contract_ids():
        p = config.STATE_DIR / store.tenant_id / "records" / f"{cid}.json"
        if p.exists():
            out.append(json.loads(p.read_text()))
        else:
            out.append({"contract_id": cid, "health": "not_scanned", "issues": []})
    return out


def resolve_issue(store: TenantStore, contract_id: str, index: int, note: str, who: str) -> dict:
    p = config.STATE_DIR / store.tenant_id / "records" / f"{contract_id}.json"
    rec = json.loads(p.read_text())
    iss = rec["issues"][index]
    iss["resolved"] = {"note": note, "by": who, "at": date.today().isoformat()}
    open_issues = [i for i in rec["issues"] if not i.get("resolved")]
    rec["health"] = _health({"issues": open_issues})
    p.write_text(json.dumps(rec, indent=2))
    return rec


FOLLOWUP_SYSTEM = """[TASK:followup]
You draft short internal follow-up emails for a proposal manager to send. Plain text, under 170 words.

Format:
To: <name and role from the contract's key personnel, or "Contracts team"> 
Subject: <contract short name>: <n> quick question(s) by <reply-by date>
Hi <first name>,
One sentence of context.
What we already have: <the relevant documents already on file, briefly, so they don't resend them>
Numbered questions, each answerable with yes/no or one line.
One line stating any decision already made (e.g. "We'll use 99.95%; the 99.99% figure won't be reused.").
Thanks, <sender>

Rules:
- Route by role: delivery facts (scope, metrics, what the team did) go to the program manager. CPARS pulls,
  contracting-officer or COR contacts, and consent from a prime/partner go to the Contracts team. If both are
  needed, write two short emails separated by a line of dashes.
- Never ask for something already in the documents listed as on file. Never restate a note back to the
  person who wrote it; refer to it ("per your note of <date>").
- If a person named in the record has left the program, address the email to their successor or the Contracts team.
- If the contract's customer agency is the same agency issuing the RFP named below, add a final line:
  "Note: <agency> is issuing this RFP. Don't contact anyone there directly; communications go through the RFP's
  contracting officer."
- If coverage gaps for the RFP are listed, ask the program manager the specific question that could close each.
- Never invent facts, names or dates. The proposal manager reviews and sends the email; the agent never does."""


def _business_days_ahead(start: date, n: int) -> date:
    d = start
    while n:
        d = d.fromordinal(d.toordinal() + 1)
        if d.weekday() < 5:
            n -= 1
    return d


def draft_followup(store: TenantStore, contract_id: str, sender: str, rfp: dict | None = None) -> str:
    rec = extract_record(store, contract_id)
    issues = [i for i in rec.get("issues", []) if not i.get("resolved")]
    if not issues:
        return "No open issues on this record. No follow-up needed."
    c = store.contract(contract_id)
    contract_doc = next((d.text for d in c.docs if d.kind == "contract"), "")
    notes = "\n\n".join(f"[{d.doc_id}]\n{d.text}" for d in c.docs if d.kind == "notes")
    reply_by = _business_days_ahead(config.TODAY, 4).strftime("%A, %B %d").replace(" 0", " ")
    brief = {"contract": rec.get("title"), "contract_number": rec.get("contract_number"),
             "customer_agency": rec.get("customer_agency"),
             "documents_on_file": [f"{d.doc_id} ({d.kind})" for d in c.docs],
             "open_issues": [{"type": i["type"], "description": i["description"]} for i in issues],
             "reply_by": reply_by}
    if rfp:
        brief["rfp"] = rfp
    resp = llm.create(task="followup", system=FOLLOWUP_SYSTEM, max_tokens=4000, messages=[{
        "role": "user", "content": f"Sender: {sender}\n\nRecord:\n{json.dumps(brief, indent=2)}\n\n"
                                   f"Contract document (for key personnel):\n{contract_doc[:6000]}\n\n"
                                   f"Internal notes on file:\n{notes[:6000] or '(none)'}"}])
    return llm.text_of(resp).strip()
