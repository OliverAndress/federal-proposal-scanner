"""OFFLINE STUB — NOT A REAL MODEL.

Used only when FPS_LLM=fake so teammates can work on the UI and run the test suite without API
credits. It produces responses in the same shape as the Claude API using crude regex heuristics.
Never use output from this mode as evidence that the agent works; the UI shows a red banner in this mode.
"""
from __future__ import annotations

import json
import re

_DOC = re.compile(r'<document title="(?P<title>[^"]+)" kind="(?P<kind>[^"]+)">\n(?P<text>.*?)\n</document>', re.S)


def _usage(payload, out_chars=400):
    inp = len(json.dumps(payload)) // 4
    return {"input_tokens": inp, "output_tokens": out_chars // 4}


def _tool(name, args, payload):
    return {"id": "fake", "type": "message", "role": "assistant", "model": "fake",
            "content": [{"type": "tool_use", "id": f"toolu_{abs(hash(json.dumps(args, sort_keys=True))) % 10**8}",
                         "name": name, "input": args}],
            "stop_reason": "tool_use", "usage": _usage(payload, len(json.dumps(args)))}


def _money(s):
    m = re.search(r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|M\b|billion|B\b)?", s or "", re.I)
    if not m:
        return 0.0
    v = float(m.group(1).replace(",", ""))
    u = (m.group(2) or "").lower()
    return v * (1e6 if u in ("million", "m") else 1e9 if u in ("billion", "b") else 1)


def _field(text, *labels):
    for lab in labels:
        m = re.search(rf"\|\s*{lab}[^|\n]*\|\s*([^|\n]+)", text, re.I) or re.search(rf"{lab}[^\n:]*:\**\s*(.+)", text, re.I)
        if m:
            return m.group(1).strip().strip("*").strip()
    return ""


def _dates(s):
    return re.findall(r"(\d{4}-\d{2}-\d{2})", s or "")


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 25]


def _extract_record(payload):
    blob = "".join(b.get("text", "") for b in payload["messages"][0]["content"])
    docs = [m.groupdict() for m in _DOC.finditer(blob)]
    contract = next((d for d in docs if d["kind"] == "contract"), docs[0] if docs else {"text": "", "title": ""})
    ct = contract["text"]
    pop = _dates(_field(ct, "period of performance"))
    tot = _money(_field(ct, "total value", "total contract value", "subcontract value", "value"))
    ann = _money(_field(ct, "annual value"))
    metrics = []
    for d in docs:
        for line in d["text"].splitlines():
            m = re.search(r"(availability|uptime|first[- ]contact resolution|csat|sla attainment|mean time to detect|mttd)[^\n]*?(\d+(?:\.\d+)?%)", line, re.I)
            if m:
                name = m.group(1).lower().replace("uptime", "availability").replace("mttd", "mean time to detect")
                q = line.strip().strip("|").strip()[:160]
                metrics.append({"name": name, "value": m.group(2), "source_doc": d["title"], "quote": q})
    issues = []
    for d in docs:
        low = d["text"].lower()
        if "retired" in low:
            s = next((x for x in _sentences(d["text"]) if "retired" in x.lower()), "")
            issues.append({"type": "stale_reference", "description": "Point of contact appears to have retired.",
                           "evidence": [{"source_doc": d["title"], "quote": s[:150]}]})
        if "consent" in low and d["kind"] == "notes":
            s = next((x for x in _sentences(d["text"]) if "consent" in x.lower()), "")
            issues.append({"type": "partner_data", "description": "Partner data lacks written consent.",
                           "evidence": [{"source_doc": d["title"], "quote": s[:150]}]})
        if d["kind"] == "cpars" and "marginal" in low:
            issues.append({"type": "marginal_rating", "description": "A CPARS area is rated Marginal.",
                           "evidence": [{"source_doc": d["title"], "quote": "Marginal"}]})
    contact = _field(ct, "point of contact", "contracting officer", "cor")
    args = {"title": next((l.lstrip("# ").strip() for l in ct.splitlines() if l.startswith("#")), contract["title"]),
            "contract_number": _field(ct, "contract number"), "customer_agency": _field(ct, "customer agency", "customer"),
            "contract_type": _field(ct, "contract type"),
            "role": "subcontractor" if re.search(r"subcontract", ct, re.I) else "prime",
            "prime_contractor": "", "total_value_usd": tot, "annual_value_usd": ann or (tot / 5 if tot else 0),
            "pop_start": pop[0] if pop else "", "pop_end": pop[1] if len(pop) > 1 else "",
            "status": "unknown", "scope_summary": " ".join(_sentences(ct)[:2])[:400],
            "scope_tags": [t for t in ["service desk", "GovCloud", "Azure", "ITIL", "FedRAMP", "SOC", "ERP", "LMS"]
                           if t.lower() in ct.lower()],
            "users_supported": 0,
            "reference_contact": {"name": contact[:60], "source_doc": contract["title"], "quote": contact[:60]},
            "cpars": [{"period": "", "ratings": {"Quality": r} , "source_doc": d["title"]}
                      for d in docs if d["kind"] == "cpars"
                      for r in re.findall(r"Quality[^\n]*?(Exceptional|Very Good|Satisfactory|Marginal)", d["text"])[:1]],
            "metrics": metrics, "issues": issues}
    return _tool("save_contract_record", args, payload)


def _intake(payload):
    rfp = payload["messages"][0]["content"]
    lines = [l.strip() for l in rfp.splitlines() if l.strip()]

    def q(pattern):
        return next((l for l in lines if re.search(pattern, l, re.I)), "")
    areas = []
    for l in lines:
        m = re.match(r"^[\-\*\s]*\(([a-d])\)\s*\**([^.:*]+)", l)
        if m and m.group(1) not in {a["id"] for a in areas}:
            label = m.group(2).strip()
            areas.append({"id": m.group(1), "label": label, "description": l[:200],
                          "search_terms": label.lower().split()[:4], "quote": l[:120]})
    due = _dates(q(r"due"))
    return _tool("save_requirements", {
        "solicitation_number": (re.search(r"\b\d{2}[A-Z0-9]+-\d{2}-R-\d{4}\b", rfp) or [""])[0],
        "title": next((l.lstrip("# ") for l in lines if l.startswith("#")), "RFP"), "agency": "",
        "due_date": due[0] if due else "2027-01-15", "max_references": 3, "recency_years": 5,
        "recency_cutoff": "2022-01-15", "min_total_value_usd": 5_000_000, "min_annual_value_usd": 1_000_000,
        "size_rule": "either", "page_limit_per_reference": "one page", "scope_areas": areas[:4],
        "required_fields": ["contract number", "customer agency", "contract type", "total value",
                            "period of performance", "role", "point of contact", "relevance", "CPARS ratings"],
        "rules": [{"text": "Subcontract references need prime's written consent", "quote": q(r"consent")[:120]}],
        "evaluation": "Recency, relevance and quality produce a performance confidence assessment.",
        "quotes": {"max_references": q(r"THREE|three \(3\)")[:120], "recency": q(r"FIVE|five \(5\)")[:120],
                   "size": q(r"5,000,000")[:120]}}, payload)


def _match(payload):
    msgs = payload["messages"]
    first = msgs[0]["content"]
    if len(msgs) == 1:
        areas = json.loads(re.search(r"Scope areas:\n(.*?)\n\nContracts", first, re.S).group(1))
        content = [{"type": "tool_use", "id": f"toolu_s{i}", "name": "search_documents",
                    "input": {"query": " ".join(a.get("search_terms") or [a["label"]])}} for i, a in enumerate(areas)]
        return {"content": content, "stop_reason": "tool_use", "usage": _usage(payload)}
    areas = json.loads(re.search(r"Scope areas:\n(.*?)\n\nContracts", first, re.S).group(1))
    contracts = json.loads(re.search(r"\(contract value intentionally omitted\):\n(.*?)\n\nSearch", first, re.S).group(1))
    hits = {}
    for m in msgs[1:]:
        if m["role"] == "user" and isinstance(m["content"], list):
            for r in m["content"]:
                for h in json.loads(r.get("content") or "[]") if r.get("type") == "tool_result" else []:
                    hits.setdefault(h["contract_id"], []).append(h["chunk_id"])
    rankings = []
    for c in contracts:
        hay = (" ".join(c.get("scope_tags") or []) + " " + (c.get("scope_summary") or "")).lower()
        scores = {a["id"]: min(3, sum(1 for t in (a.get("search_terms") or []) if t.lower() in hay)) for a in areas}
        tot = sum(scores.values())
        rel = "Very Relevant" if tot >= 5 else "Relevant" if tot >= 3 else "Somewhat Relevant" if tot >= 1 else "Not Relevant"
        rankings.append({"contract_id": c["contract_id"], "area_scores": scores, "relevance": rel,
                         "reason": "[offline stub] keyword overlap between scope tags and RFP areas.",
                         "evidence_chunk_ids": hits.get(c["contract_id"], [])[:3]})
    return _tool("submit_ranking", {"rankings": rankings, "coverage_gaps": []}, payload)


def _draft(payload):
    content = payload["messages"][0]["content"]
    docs = [b for b in content if b.get("type") == "document"]
    blocks = [{"type": "text", "text": "### [Offline stub draft]\n\n"}]
    for di, d in enumerate(docs):
        text = d["source"]["data"]
        for s in _sentences(text)[:2 if d["title"].endswith("contract.md") else 1]:
            start = text.find(s)
            blocks.append({"type": "text", "text": s + " ", "citations": [{
                "type": "char_location", "cited_text": s, "document_index": di, "document_title": d["title"],
                "start_char_index": start, "end_char_index": start + len(s)}]})
    blocks.append({"type": "text", "text": "\n\nMeridian consistently exceeded every target. "})
    if any("retired" in d["source"]["data"].lower() for d in docs):
        blocks.append({"type": "text", "text": "[NEEDS INPUT: current point of contact] "})
    return {"content": blocks, "stop_reason": "end_turn", "usage": _usage(payload, 1500)}


def respond(task: str, payload: dict) -> dict:
    if task == "extract_record":
        return _extract_record(payload)
    if task == "intake":
        return _intake(payload)
    if task == "match":
        return _match(payload)
    if task == "draft":
        return _draft(payload)
    if task == "followup":
        return {"content": [{"type": "text", "text": "Subject: [Offline stub] Please update the contract record\n\nHi — "
                             "could you help close the open items on this record? Thanks."}],
                "usage": _usage(payload)}
    return {"content": [{"type": "text", "text": "[offline stub]"}], "usage": _usage(payload)}
