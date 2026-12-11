"""RFP intake: pull the past-performance rules out of a solicitation into an editable checklist.

Each rule carries a verbatim quote from the RFP, and code checks the quote is really there, so a person
can see exactly which sentence a requirement came from (journey map pain point: 'misreads a criterion').
"""
from __future__ import annotations

from datetime import date, timedelta

from . import llm
from .grounding import quote_in_doc
from .records import _as_list, _as_number, _s

REQ_TOOL = {
    "name": "save_requirements",
    "description": "Save the past performance requirements of the solicitation.",
    "input_schema": {
        "type": "object",
        "properties": {
            "solicitation_number": {"type": "string"},
            "title": {"type": "string"},
            "agency": {"type": "string"},
            "due_date": {"type": "string", "description": "Proposal due date YYYY-MM-DD"},
            "max_references": {"type": "integer"},
            "recency_years": {"type": "number"},
            "recency_cutoff": {"type": "string", "description": "Earliest acceptable date of performance, YYYY-MM-DD, if stated or derivable"},
            "min_total_value_usd": {"type": "number", "description": "0 if none"},
            "min_annual_value_usd": {"type": "number", "description": "0 if none"},
            "size_rule": {"type": "string", "enum": ["either", "both", "total_only", "annual_only", "none"],
                          "description": "Whether total OR annual threshold suffices (either) or both are needed"},
            "page_limit_per_reference": {"type": "string"},
            "scope_areas": {"type": "array", "items": {"type": "object", "properties": {
                "id": {"type": "string", "description": "Short id like 'a'"},
                "label": {"type": "string", "description": "Short label, e.g. 'Enterprise IT service desk'"},
                "description": {"type": "string", "description": "What relevant experience looks like, 1-2 sentences"},
                "search_terms": {"type": "array", "items": {"type": "string"}},
                "quote": {"type": "string"}}, "required": ["id", "label", "description", "search_terms", "quote"]}},
            "required_fields": {"type": "array", "items": {"type": "string"},
                                "description": "Information each reference must include"},
            "rules": {"type": "array", "description": "Every other rule that affects which references can be used or how they're written",
                      "items": {"type": "object", "properties": {"text": {"type": "string"}, "quote": {"type": "string"}},
                                "required": ["text", "quote"]}},
            "evaluation": {"type": "string", "description": "How past performance will be rated, 2-3 sentences"},
            "quotes": {"type": "object", "description": "Verbatim RFP quotes backing max_references, recency, size thresholds",
                       "properties": {"max_references": {"type": "string"}, "recency": {"type": "string"},
                                      "size": {"type": "string"}}},
        },
        "required": ["solicitation_number", "title", "due_date", "max_references", "recency_years",
                     "min_total_value_usd", "min_annual_value_usd", "size_rule", "scope_areas",
                     "required_fields", "rules", "evaluation", "quotes"],
    },
}

SYSTEM = """[TASK:intake]
You read federal solicitations for a proposal team. Extract ONLY the rules for the past performance
volume (usually Section L instructions and Section M evaluation factors) by calling save_requirements.
Every quote must be copied verbatim from the RFP. Do not infer rules that are not written. If the RFP
defines scope areas for relevance, use its own lettering and wording. If it only asks for work "of a similar
scope" without defining areas, derive 3-5 scope areas from the statement of work (Section C), letter them
(a), (b), ..., start each description with "From the statement of work:", and quote the SOW sentence each
one comes from. Never invent requirements that aren't in the document."""


def _sanitize(req: dict) -> dict:
    """Tool inputs aren't schema-enforced: coerce to the shapes the pipeline and UI rely on."""
    for k in ("solicitation_number", "title", "agency", "due_date", "recency_cutoff", "size_rule",
              "page_limit_per_reference", "evaluation"):
        req[k] = _s(req.get(k))
    for k in ("recency_years", "min_total_value_usd", "min_annual_value_usd"):
        req[k] = _as_number(req.get(k))
    req["max_references"] = int(_as_number(req.get("max_references"))) or 3
    if req["size_rule"] not in ("either", "both", "total_only", "annual_only", "none"):
        req["size_rule"] = "either"
    areas = []
    for n, a in enumerate(_as_list(req.get("scope_areas"))):
        if not isinstance(a, dict):
            continue
        a["id"] = _s(a.get("id")).strip().strip("()").lower() or chr(ord("a") + n % 26)
        for k in ("label", "description", "quote"):
            a[k] = _s(a.get(k))
        a["label"] = a["label"] or a["description"][:60] or a["id"]
        a["search_terms"] = [_s(t) for t in _as_list(a.get("search_terms")) if not isinstance(t, (dict, list))]
        areas.append(a)
    if not areas:
        raise llm.LLMError("The agent found no scope areas in this RFP. Try reading it again.")
    req["scope_areas"] = areas
    req["required_fields"] = [_s(t) for t in _as_list(req.get("required_fields")) if not isinstance(t, (dict, list))]
    req["rules"] = [{**r, "text": _s(r.get("text")), "quote": _s(r.get("quote"))}
                    for r in _as_list(req.get("rules")) if isinstance(r, dict)]
    q = req.get("quotes")
    req["quotes"] = {_s(k): _s(v) for k, v in q.items()} if isinstance(q, dict) else {}
    return req


def extract_requirements(rfp_text: str, project_id: str | None = None) -> dict:
    req = _sanitize(llm.call_tool(task="intake", system=SYSTEM, project_id=project_id, tool=REQ_TOOL,
                                  messages=[{"role": "user", "content": f"<rfp>\n{rfp_text}\n</rfp>"}]))
    # Verify every quote against the RFP text.
    checks = []
    for k, q in req["quotes"].items():
        checks.append({"field": k, "quote": q, "verified": quote_in_doc(q or "", rfp_text)})
    for a in req.get("scope_areas", []):
        a["verified"] = quote_in_doc(a.get("quote", ""), rfp_text)
    for r in req.get("rules", []):
        r["verified"] = quote_in_doc(r.get("quote", ""), rfp_text)
    req["quote_checks"] = checks
    # Derive the cutoff if the model didn't state it (or stated it in a form code can't read: an
    # unreadable cutoff would silently switch the recency check off).
    try:
        req["recency_cutoff"] = date.fromisoformat(req["recency_cutoff"][:10]).isoformat()
    except ValueError:
        req["recency_cutoff"] = ""
    if not req["recency_cutoff"] and req["due_date"] and req["recency_years"]:
        try:
            due = date.fromisoformat(req["due_date"][:10])
            req["recency_cutoff"] = (due - timedelta(days=round(365.25 * req["recency_years"]))).isoformat()
        except (ValueError, OverflowError):
            pass
    req["confirmed_by_human"] = False
    return req
