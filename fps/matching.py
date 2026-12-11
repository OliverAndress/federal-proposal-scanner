"""Search & score: an agent loop that finds the best past contracts for each scope area of the RFP.

The agent has three tools: search_documents (tenant-scoped BM25), get_contract_record, submit_ranking.
It searches, looks for gaps (a scope area with weak evidence), searches again with new wording, then
submits per-area scores with reasons and evidence. Eligibility (recency window, size threshold) is
decided by code, not the model, and contract value is deliberately kept out of the relevance score.
"""
from __future__ import annotations

import json
import re
from datetime import date

from . import llm, projects
from .index import get_index
from .records import cached_records
from .store import TenantStore

MAX_TURNS = 14
# Contract value is kept out of everything the agent sees while it scores relevance.
HIDDEN_FROM_AGENT = {"total_value_usd", "annual_value_usd"}

TOOLS = [
    {"name": "search_documents",
     "description": "Keyword search over this company's contract documents (contracts, status reports, CPARS, prior proposals). Returns matching passages with chunk ids.",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string"},
         "contract_id": {"type": "string", "description": "Optional: restrict to one contract"}},
         "required": ["query"]}},
    {"name": "get_contract_record",
     "description": "Get the full structured record for one contract, including metrics and open issues.",
     "input_schema": {"type": "object", "properties": {"contract_id": {"type": "string"}}, "required": ["contract_id"]}},
    {"name": "submit_ranking",
     "description": "Submit final relevance scores for EVERY contract. Call once, at the end.",
     "input_schema": {"type": "object", "properties": {
         "rankings": {"type": "array", "items": {"type": "object", "properties": {
             "contract_id": {"type": "string"},
             "area_scores": {"type": "object", "additionalProperties": {"type": "integer", "minimum": 0, "maximum": 3},
                             "description": "scope area id -> 0 none, 1 slight, 2 relevant, 3 very relevant"},
             "relevance": {"type": "string", "enum": ["Very Relevant", "Relevant", "Somewhat Relevant", "Not Relevant"]},
             "reason": {"type": "string", "description": "1-2 sentences a proposal manager can check"},
             "evidence_chunk_ids": {"type": "array", "items": {"type": "string"}}},
             "required": ["contract_id", "area_scores", "relevance", "reason", "evidence_chunk_ids"]}},
         "coverage_gaps": {"type": "array", "items": {"type": "string"},
                           "description": "Scope areas no eligible contract covers well, and what evidence would help"}},
         "required": ["rankings", "coverage_gaps"]}},
]

SYSTEM = """[TASK:match]
You help a proposal manager choose past performance references for a federal RFP.
Score how relevant each past contract is to each scope area of the RFP (0-3), judged on SCOPE and
COMPLEXITY of the work performed.

Rules:
- Do not reward contract dollar value, prestige or glowing ratings when judging relevance. A large,
  well-rated contract doing different work is NOT relevant. (Size and recency are checked separately by code.)
- Base every score on evidence you retrieved. Search for each scope area. If an area looks thin,
  search again with different wording (synonyms, tools, standards) before concluding it is a gap.
- Cite the chunk ids that support each contract's scores.
- Score every contract listed, including ones marked ineligible, so the manager can see what was excluded.
- Finish by calling submit_ranking exactly once."""


_clean_blocks = llm.clean_blocks


def _int(v) -> int:
    try:
        return max(0, min(3, int(float(v))))
    except (TypeError, ValueError):
        return 0


def _d(s):
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def eligibility(rec: dict, req: dict) -> list[dict]:
    """Return a list of reasons the contract can't be used (empty = eligible)."""
    reasons = []
    cutoff = _d(req.get("recency_cutoff"))
    end = _d(rec.get("pop_end"))
    if cutoff and end and end < cutoff:
        reasons.append({"type": "out_of_recency",
                        "text": f"Ended {end.isoformat()}, before the RFP's recency cutoff of {cutoff.isoformat()}."})
    tot, ann = float(rec.get("total_value_usd") or 0), float(rec.get("annual_value_usd") or 0)
    mt, ma = float(req.get("min_total_value_usd") or 0), float(req.get("min_annual_value_usd") or 0)
    rule = req.get("size_rule") or "either"
    meets_t = mt == 0 or tot >= mt
    meets_a = ma == 0 or ann >= ma
    ok = {"either": meets_t or meets_a, "both": meets_t and meets_a, "total_only": meets_t,
          "annual_only": meets_a, "none": True}.get(rule, meets_t or meets_a)
    if not ok:
        reasons.append({"type": "below_size_threshold",
                        "text": f"Total ${tot:,.0f} / annual ${ann:,.0f} is below the RFP size threshold "
                                f"(${mt:,.0f} total or ${ma:,.0f} per year)."})
    return reasons


def _compact(rec: dict) -> dict:
    return {k: rec.get(k) for k in ("contract_id", "title", "customer_agency", "role", "prime_contractor",
                                    "pop_start", "pop_end", "status", "scope_summary", "scope_tags", "users_supported")} | {
        "cpars": [c.get("ratings") for c in rec.get("cpars", [])],
        "open_issue_types": sorted({i["type"] for i in rec.get("issues", []) if not i.get("resolved")})}


def run_match(store: TenantStore, proj: dict) -> dict:
    req = proj["requirements"]
    records = {r["contract_id"]: r for r in cached_records(store)}
    if any(r.get("health") == "not_scanned" for r in records.values()):
        raise RuntimeError("Scan the library first.")
    index = get_index(store)

    elig = {cid: eligibility(r, req) for cid, r in records.items()}
    contracts_brief = [_compact(r) | {"eligible": not elig[cid], "ineligible_because": [e["text"] for e in elig[cid]]}
                       for cid, r in records.items()]
    areas = [{k: a.get(k) for k in ("id", "label", "description", "search_terms")} for a in req["scope_areas"]]

    messages = [{"role": "user", "content":
                 f"RFP: {req.get('title')} ({req.get('solicitation_number')})\n"
                 f"Scope areas:\n{json.dumps(areas, indent=2)}\n\n"
                 f"Contracts on file (contract value intentionally omitted):\n{json.dumps(contracts_brief, indent=2)}\n\n"
                 f"Search the documents, then submit_ranking."}]
    trace, seen_chunks, submitted = [], {}, None
    for turn in range(MAX_TURNS):
        # Sonnet 5.5 rejects forced tool use (tool_choice "any"/"tool" -> 400), so the loop runs on
        # "auto" and steers with instructions instead.
        resp = llm.create(task="match", system=SYSTEM, messages=messages, tools=TOOLS, tool_choice={"type": "auto"},
                          max_tokens=16000, project_id=proj["id"])
        prev = _clean_blocks(resp.get("content") or [])
        if prev:
            messages.append({"role": "assistant", "content": prev})
        results = []
        for block in resp.get("content") or []:
            if block.get("type") != "tool_use":
                continue
            name, args = block["name"], block.get("input")
            args = args if isinstance(args, dict) else {}
            if name == "search_documents":
                query = str(args.get("query") or "")
                cid = args.get("contract_id") if isinstance(args.get("contract_id"), str) else None
                hits = index.search(query, k=6, contract_id=cid if cid in records else None)
                for h in hits:
                    seen_chunks[h["chunk_id"]] = h
                trace.append({"tool": name, "query": query, "contract_id": cid if cid in records else None,
                              "hits": [h["chunk_id"] for h in hits]})
                payload = [{"chunk_id": h["chunk_id"], "contract_id": h["contract_id"], "text": h["text"][:900]} for h in hits]
                results.append({"type": "tool_result", "tool_use_id": block["id"], "content": json.dumps(payload)})
            elif name == "get_contract_record":
                cid = str(args.get("contract_id") or "")
                rec = records.get(cid)
                trace.append({"tool": name, "contract_id": cid})
                body = json.dumps({k: v for k, v in (rec or {}).items()
                                   if not k.startswith("_") and k not in HIDDEN_FROM_AGENT})[:6000] if rec else "unknown contract"
                results.append({"type": "tool_result", "tool_use_id": block["id"], "content": body})
            elif name == "submit_ranking":
                if isinstance(args.get("rankings"), str):  # arrays sometimes arrive as JSON strings
                    try:
                        args["rankings"] = json.loads(args["rankings"])
                    except ValueError:
                        args["rankings"] = []
                ranks = [r for r in (args.get("rankings") or []) if isinstance(r, dict)] \
                    if isinstance(args.get("rankings"), list) else []
                if ranks:
                    args["rankings"] = ranks
                    submitted = args
                    trace.append({"tool": name, "n": len(ranks)})
                    results.append({"type": "tool_result", "tool_use_id": block["id"], "content": "received"})
                else:
                    results.append({"type": "tool_result", "tool_use_id": block["id"], "is_error": True,
                                    "content": "rankings was empty or malformed. Call submit_ranking again with one entry per contract."})
            else:
                results.append({"type": "tool_result", "tool_use_id": block["id"], "is_error": True,
                                "content": "unknown tool"})
        if submitted:
            break
        left = MAX_TURNS - 1 - turn
        nudge = ("Please continue using the tools, then call submit_ranking." if left > 2 else
                 "You are out of search budget. Call submit_ranking now with scores for every contract.")
        if not results or left <= 2:
            results.append({"type": "text", "text": nudge})  # tool_result blocks must come first
        messages.append({"role": "user", "content": results})
    if not submitted:
        raise llm.LLMError("Agent did not submit a ranking")

    # Assemble ranking with code-side eligibility and bias check.
    weights = {a["id"]: 1.0 for a in req["scope_areas"]}
    rows = []
    area_key = {}
    for a in req["scope_areas"]:
        area_key[str(a["id"]).strip("() ").lower()] = a["id"]
        area_key[str(a.get("label") or "").strip().lower()] = a["id"]
    for r in submitted.get("rankings", []):
        cid = r.get("contract_id")
        if cid not in records or any(x["contract_id"] == cid for x in rows):
            continue
        rec = records[cid]
        raw_scores = r.get("area_scores") if isinstance(r.get("area_scores"), dict) else {}
        # The model may key scores "(a)", "A" or by label; map them back to the checklist's ids.
        scores = {area_key[str(k).strip("() ").lower()]: _int(v) for k, v in raw_scores.items()
                  if str(k).strip("() ").lower() in area_key}
        score = sum(scores.values())
        chunk_ids = r.get("evidence_chunk_ids") if isinstance(r.get("evidence_chunk_ids"), list) else []
        ev = [{"chunk_id": c, "doc_id": seen_chunks[c]["doc_id"], "text": seen_chunks[c]["text"][:600]}
              for c in chunk_ids if isinstance(c, str) and c in seen_chunks]
        rows.append({"contract_id": cid, "title": rec.get("title"), "customer_agency": rec.get("customer_agency"),
                     "role": rec.get("role"), "total_value_usd": rec.get("total_value_usd"),
                     "pop_start": rec.get("pop_start"), "pop_end": rec.get("pop_end"),
                     "area_scores": scores, "score": score, "max_score": 3 * len(weights),
                     "relevance": str(r.get("relevance") or ""), "reason": str(r.get("reason") or ""), "evidence": ev,
                     "ineligible": elig[cid],
                     "open_issues": [{"type": i["type"], "severity": i["severity"], "description": i["description"]}
                                     for i in rec.get("issues", []) if not i.get("resolved")]})
    for cid in records:  # anything the model skipped
        if cid not in {x["contract_id"] for x in rows}:
            rec = records[cid]
            rows.append({"contract_id": cid, "title": rec.get("title"), "score": 0, "max_score": 3 * len(weights),
                         "relevance": "Not scored", "reason": "The agent did not score this contract.", "evidence": [],
                         "area_scores": {}, "ineligible": elig[cid], "total_value_usd": rec.get("total_value_usd"),
                         "customer_agency": rec.get("customer_agency"), "role": rec.get("role"),
                         "pop_start": rec.get("pop_start"), "pop_end": rec.get("pop_end"),
                         "open_issues": [{"type": i["type"], "severity": i["severity"], "description": i["description"]}
                                         for i in rec.get("issues", []) if not i.get("resolved")]})
    rows.sort(key=lambda x: (bool(x["ineligible"]), -x["score"]))
    for i, x in enumerate(rows, 1):
        x["rank"] = i

    # Bias check: show where the biggest contract landed and that value wasn't scored.
    biggest = max(rows, key=lambda x: float(x.get("total_value_usd") or 0))
    bias_note = (f"The largest contract ({biggest['contract_id']}, ${float(biggest.get('total_value_usd') or 0)/1e6:.1f}M) "
                 f"ranked #{biggest['rank']}. Contract value was hidden from the agent and not used in relevance scores.")

    # Same agency as the RFP: during an open solicitation, contact goes through the contracting officer only.
    def _acr(name):
        m = re.search(r"\(([A-Z]{2,8})\)", name or "")
        return m.group(1) if m else (name or "").strip().lower()
    rfp_ag = _acr(req.get("agency") or req.get("title"))
    for x in rows:
        x["same_agency_as_rfp"] = bool(rfp_ag) and _acr(x.get("customer_agency")) == rfp_ag
    # A reference with no usable contact, or partner data without consent, isn't pre-selected.
    risky = {"stale_reference", "partner_data"}
    for x in rows:
        x["conditional"] = [i["description"] for i in x["open_issues"] if i["type"] in risky and i["severity"] == "blocking"]
    eligible = [x for x in rows if not x["ineligible"]]
    n = int(req.get("max_references") or 3)
    # Never suggest a contract the agent itself scored as not relevant; leave the slot for a person to fill.
    # Pre-select only real matches (score of at least 2, i.e. at least one area rated "relevant"); weaker ones stay
    # visible and selectable, but a person has to choose them.
    eligible = [x for x in eligible if x["score"] >= 2 and x.get("relevance") != "Not Relevant"]
    eligible = [x for x in eligible if not x["conditional"]]  # contact/consent problems: a person decides
    gaps = submitted.get("coverage_gaps")
    gaps = [gaps] if isinstance(gaps, str) and gaps.strip() else gaps if isinstance(gaps, list) else []
    proj["ranking"] = {"rows": rows, "coverage_gaps": [str(g) for g in gaps], "trace": trace,
                       "bias_note": bias_note}
    proj["selection"] = [x["contract_id"] for x in eligible[:n]]
    proj["stage"] = "match"
    projects.log(proj, "agent", f"Ran {sum(1 for t in trace if t['tool']=='search_documents')} searches and "
                                f"scored {len(rows)} contracts; suggested {', '.join(proj['selection'])}.")
    return proj
