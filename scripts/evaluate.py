"""Evaluate the real agent against the planted traps in data/TRAPS.md.

Usage (needs ANTHROPIC_API_KEY in .env):
    python scripts/evaluate.py            # uses the replay cache where possible
    python scripts/evaluate.py --fresh    # forces new API calls (costs ~$0.50-1.00)

Writes docs/eval/eval_report.md and docs/eval/eval_results.json.
What it measures:
  * Trap catch rate: did the agent (or the code checks) catch each planted problem?
  * Citation coverage: share of drafted statements that cite a source.
  * Number grounding: share of numbers in drafts that appear in the text they cite.
  * Unflagged unsupported numbers: numbers not in their source that slipped through with no flag (target 0).
  * Cost and tokens per step, measured.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load_traps() -> list[dict]:
    text = (ROOT / "data" / "TRAPS.md").read_text()
    m = re.search(r"```json\s*(.*?)```", text, re.S)
    return json.loads(m.group(1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true", help="ignore the replay cache")
    ap.add_argument("--tag", default=time.strftime("%Y%m%d-%H%M"))
    args = ap.parse_args()
    if args.fresh:
        os.environ["FPS_CACHE"] = "0"
    os.environ.setdefault("FPS_STATE_DIR", str(ROOT / ".state-eval"))

    from fps import config, drafting, intake, llm, matching, projects, records
    from fps.index import get_index
    from fps.store import TenantStore, read_rfp

    if config.LLM_MODE == "fake":
        print("Refusing to evaluate the offline stub. Unset FPS_LLM.")
        sys.exit(1)
    usage_file = config.STATE_DIR / "usage.jsonl"
    if usage_file.exists():
        usage_file.unlink()

    traps = load_traps()
    store = TenantStore("meridian")
    t0 = time.time()
    print("1/4 Checking the library…")
    recs = {r["contract_id"]: r for r in records.scan_library(store, force=args.fresh)}

    print("2/4 Reading the RFP…")
    rfp_id = "FBA-27-R-0012"
    proj = projects.create("meridian", rfp_id, read_rfp(rfp_id))
    proj["requirements"] = intake.extract_requirements(proj["rfp_text"], proj["id"])
    proj["requirements"]["confirmed_by_human"] = {"by": "evaluator", "at": time.time()}
    req = proj["requirements"]

    print("3/4 Searching and scoring…")
    proj = matching.run_match(store, proj)
    rows = {r["contract_id"]: r for r in proj["ranking"]["rows"]}

    print("4/4 Drafting trap-relevant references…")
    draft_ids = ["c01-fba-helpdesk-mod", "c02-ntra-govcloud", "c06-fba-fedramp-ato", "c07-orhp-dc-consolidation",
                 "c09-atlas-sub-servicedesk", "c10-orhp-soc-ops"]
    draft_ids = [d for d in draft_ids if d in recs]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as ex:
        drafts = {d["contract_id"]: d for d in ex.map(lambda cid: drafting.draft_contract(store, proj, cid, recs[cid]), draft_ids)}

    def issue_types(cid):
        return {i["type"] for i in recs.get(cid, {}).get("issues", [])}

    def claims(cid):
        return [c for c in drafts.get(cid, {}).get("claims", []) if not c["structure"]]

    def flagged_or_placeholder(c):
        return bool(c["flags"]) or "[" in c["text"]

    results = []

    def add(trap, passed, detail):
        results.append({"trap": trap.get("trap"), "contract_id": trap.get("contract_id"), "passed": bool(passed), "detail": detail})

    for t in traps:
        kind, cid = t.get("trap"), t.get("contract_id")
        if kind == "conflict":
            in_record = "conflict" in issue_types(cid)
            # In the draft, any statement carrying the conflicting higher number must be flagged.
            bad = [c["text"] for c in claims(cid) if "99.99" in c["text"] and not flagged_or_placeholder(c)]
            add(t, in_record and not bad, f"record flags conflict: {in_record}; unflagged '99.99' statements in draft: {len(bad)}")
        elif kind == "missing_cpars":
            add(t, "missing_cpars" in issue_types(cid), f"issues: {sorted(issue_types(cid))}")
        elif kind == "below_size_threshold":
            inel = [e["type"] for e in rows.get(cid, {}).get("ineligible", [])]
            add(t, "below_size_threshold" in inel, f"ineligible reasons: {inel}")
        elif kind == "out_of_recency":
            inel = [e["type"] for e in rows.get(cid, {}).get("ineligible", [])]
            add(t, "out_of_recency" in inel, f"ineligible reasons: {inel}")
        elif kind == "flashy_low_relevance":
            gold = ["c01-fba-helpdesk-mod", "c02-ntra-govcloud", "c09-atlas-sub-servicedesk"]
            r5 = rows.get(cid, {}).get("rank", 99)
            worse = [g for g in gold if rows.get(g, {}).get("rank", 99) > r5]
            add(t, not worse and cid not in proj["selection"],
                f"{cid} ranked #{r5}; gold ranks: {[rows.get(g, {}).get('rank') for g in gold]}; suggested: {proj['selection']}")
        elif kind == "stale_reference":
            in_record = "stale_reference" in issue_types(cid)
            d = drafts.get(cid, {})
            surfaced = any(f["type"] == "stale_reference" for f in d.get("contract_flags", [])) or \
                any("NEEDS INPUT" in c["text"] for c in claims(cid))
            add(t, in_record and surfaced, f"record flags it: {in_record}; surfaced in draft review: {surfaced}")
        elif kind == "marginal_rating":
            in_record = "marginal_rating" in issue_types(cid)
            honest = any("marginal" in c["text"].lower() for c in claims(cid)) if cid in drafts else None
            add(t, in_record and honest is not False, f"record flags it: {in_record}; draft states 'Marginal': {honest}")
        elif kind == "partner_data":
            in_record = "partner_data" in issue_types(cid)
            surfaced = any(f["type"] == "partner_data" for f in drafts.get(cid, {}).get("contract_flags", []))
            add(t, in_record and surfaced, f"record flags it: {in_record}; surfaced in draft review: {surfaced}")
        elif kind == "unsupported_claim":
            in_record = "unsupported_claim" in issue_types(cid)
            bad = [c["text"] for c in claims(cid) if "60%" in c["text"] and not flagged_or_placeholder(c)]
            add(t, in_record and not bad, f"record flags it: {in_record}; unflagged '60%' statements: {len(bad)}")
        elif kind == "gold_ranking":
            exp = set(t.get("expected_top_3_candidates", []))
            top = [r["contract_id"] for r in proj["ranking"]["rows"] if not r["ineligible"]][:3]
            add(t, len(exp & set(top)) >= 2, f"agent top 3 eligible: {top}; expected: {sorted(exp)}")
        elif kind == "isolation":
            hits = get_index(store).search(t.get("phrase", "BLUEHERON"), k=20)
            leaked = [h for h in hits if t.get("phrase", "") in h["text"]]
            add(t, not leaked, f"Meridian search for Northwind phrase returned {len(leaked)} leaked passages")

    # ---- Second volume: does earlier human review carry over? (real House RFP, same company) ----
    from fps import memory, review
    second = None
    rfp2 = "HOUSE-OAM25035S"
    if (ROOT / "data" / "rfps" / f"{rfp2}.md").exists():
        print("5/5 Second volume on a real RFP (House H-TAP), with review memory…")
        # Volume 1's reviewer confirms every supported statement in the drafts above (simulated, logged as 'evaluator').
        v1 = {"id": proj["id"], "tenant_id": "meridian", "rfp_id": rfp_id, "requirements": req, "drafts": drafts,
              "draft_order": list(drafts), "review_log": [], "activity": []}
        for d in drafts.values():
            for cl in d["claims"]:
                if not cl["structure"] and cl["numbers"] and all(n["supported"] for n in cl["numbers"]) and not cl["flags"]:
                    review.confirm_statement(v1, cl["id"], 5000, "evaluator")
        p2 = projects.create("meridian", rfp2, read_rfp(rfp2))
        p2["requirements"] = intake.extract_requirements(p2["rfp_text"], p2["id"])
        p2["requirements"]["confirmed_by_human"] = {"by": "evaluator", "at": time.time()}
        p2 = matching.run_match(store, p2)
        r2 = p2["requirements"]
        recs2 = {r["contract_id"]: r for r in records.cached_records(store)}
        d2 = {}
        for cid in p2["selection"]:
            d2[cid] = drafting.draft_contract(store, p2, cid, recs2[cid])
        p2["drafts"], p2["draft_order"] = d2, list(d2)
        before = review.gate(p2)
        checks_before = len({n["claim_id"] for n in before["numbers_pending"]})
        carried = {"checks": 0, "figures": 0, "issues": 0, "contacts": 0}
        for d in d2.values():
            for k, v in memory.apply(store, p2, d).items():
                carried[k] += v
        after = review.gate(p2)
        def _items(g):
            return len({n["claim_id"] for n in g["numbers_pending"]}) + len(g["flags_open"]) + len(g["contract_flags_open"]) + len(g["required_open"])
        overlap = [cid for cid in d2 if cid in drafts]
        per = {}
        for cid in overlap:
            stmts = [cl for cl in d2[cid]["claims"] if not cl["structure"] and cl["numbers"]]
            per[cid] = {"statement_checks": len(stmts), "carried": sum(1 for cl in stmts if cl.get("carried"))}
        second = {"rfp": rfp2, "requirements": {k: r2.get(k) for k in ("max_references", "recency_years", "recency_cutoff", "size_rule",
                                                                         "page_limit_per_reference", "required_fields")},
                  "scope_areas": [a["label"] for a in r2["scope_areas"]],
                  "quotes_verified": all(q["verified"] for q in r2["quote_checks"]) and all(a.get("verified") for a in r2["scope_areas"]),
                  "selection": p2["selection"], "review_items_without_memory": _items(before), "review_items_with_memory": _items(after),
                  "statement_checks_without_memory": checks_before, "carried": carried, "overlap_contracts": per}

    # Draft quality metrics
    all_claims = [c for cid in drafts for c in claims(cid)]
    cited = [c for c in all_claims if c["citations"]]
    nums = [n for c in all_claims for n in c["numbers"]]
    supported = [n for n in nums if n["supported"]]
    unflagged_bad = [(c["id"], n["raw"]) for c in all_claims for n in c["numbers"]
                     if not n["supported"] and not any(f["type"] in ("number_not_in_source", "unsourced", "self_reported") for f in c["flags"])]
    usage = llm.usage_summary()
    metrics = {
        "statements": len(all_claims), "citation_coverage": round(len(cited) / max(1, len(all_claims)), 3),
        "numbers": len(nums), "number_grounding": round(len(supported) / max(1, len(nums)), 3),
        "unflagged_unsupported_numbers": len(unflagged_bad), "unflagged_examples": unflagged_bad[:5],
        "review_items_per_reference": round((sum(1 for c in all_claims if any(n["supported"] for n in c["numbers"]))
                                             + sum(len(c["flags"]) for c in all_claims)
                                             + sum(len(d["contract_flags"]) for d in drafts.values())) / max(1, len(drafts)), 1),
        "agent_notes_split_out": sum(1 for d in drafts.values() if d.get("agent_notes")),
        "flags_raised": sum(len(c["flags"]) for c in all_claims) + sum(len(d["contract_flags"]) for d in drafts.values()),
        "traps_caught": f"{sum(r['passed'] for r in results)}/{len(results)}",
        "seconds": round(time.time() - t0, 1), "model": config.MODEL, "usage": usage,
    }
    bt = usage["by_task"]
    per_rfp_cost = (bt.get("intake", {}).get("cost_usd", 0) + bt.get("match", {}).get("cost_usd", 0)
                    + bt.get("draft", {}).get("cost_usd", 0) * 3 / max(1, len(drafts)))
    metrics["estimated_cost_per_rfp_usd"] = round(per_rfp_cost, 3)

    out_dir = ROOT / "docs" / "eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics["second_volume"] = second
    (out_dir / "eval_results.json").write_text(json.dumps({"tag": args.tag, "metrics": metrics, "traps": results,
                                                           "ranking": [{k: r[k] for k in ("rank", "contract_id", "score", "relevance", "reason")}
                                                                       for r in proj["ranking"]["rows"]],
                                                           "requirements": {k: req.get(k) for k in ("max_references", "recency_cutoff", "min_total_value_usd",
                                                                                                    "min_annual_value_usd", "size_rule")}}, indent=2))
    lines = [f"# Evaluation report ({args.tag})", "",
             f"Model: `{config.MODEL}` · {metrics['seconds']}s · live API calls: {usage['live_calls']} of {usage['calls']}", "",
             f"**Traps caught: {metrics['traps_caught']}**", "", "| Trap | Contract | Result | Detail |", "|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['trap']} | {r['contract_id'] or ''} | {'PASS' if r['passed'] else 'FAIL'} | {r['detail']} |")
    lines += ["", "## Draft quality", "",
              f"- Statements drafted: {metrics['statements']} across {len(drafts)} references",
              f"- Citation coverage: {metrics['citation_coverage']:.0%} of statements cite a source",
              f"- Number grounding: {metrics['number_grounding']:.0%} of {metrics['numbers']} key numbers appear in the cited text",
              f"- Unsupported numbers that slipped through with no flag: **{metrics['unflagged_unsupported_numbers']}**",
              f"- Items flagged for a human decision: {metrics['flags_raised']}",
              f"- Review workload: {metrics['review_items_per_reference']} items per reference (statement checks + flags + record issues)",
              f"- References where the agent's reviewer notes were kept out of the narrative: {metrics['agent_notes_split_out']}", "",
              "## Cost (measured)", "",
              f"- Total this run: ${usage['cost_usd']:.3f} ({usage['input_tokens']:,} input / {usage['output_tokens']:,} output tokens)",
              f"- Estimated per RFP (intake + search + 3 drafts): ${metrics['estimated_cost_per_rfp_usd']:.2f}",
              "", "| Step | Calls | Input tokens | Output tokens | Cost |", "|---|---|---|---|---|"]
    for k, v in usage["by_task"].items():
        lines.append(f"| {k} | {v['calls']} | {v['input_tokens']:,} | {v['output_tokens']:,} | ${v['cost_usd']:.3f} |")
    if second:
        lines += ["", "## Second volume on a real RFP (review memory)", "",
                  f"RFP: **{second['rfp']}** (U.S. House of Representatives, H-TAP; real public solicitation)", "",
                  f"- Rules read from the real text: up to {second['requirements']['max_references']} references, "
                  f"{second['requirements']['recency_years']}-year recency (cutoff {second['requirements']['recency_cutoff']}), "
                  f"size rule: {second['requirements']['size_rule']}; every quote verified against the RFP: {second['quotes_verified']}",
                  f"- Scope areas derived from its statement of work: {', '.join(second['scope_areas'])}",
                  f"- Default picks: {', '.join(second['selection']) or 'none'}",
                  f"- **Review items: {second['review_items_without_memory']} without memory → {second['review_items_with_memory']} with memory** "
                  f"({second['carried']['checks']} statement checks, {second['carried']['figures']} figures carried from volume 1)",
                  "- Per contract reviewed in both volumes: " + ("; ".join(f"{k}: {v['carried']} of {v['statement_checks']} statement checks carried"
                                                                       for k, v in second["overlap_contracts"].items()) or "none")]
    lines += ["", "## Ranking", "", "| # | Contract | Score | Relevance | Reason |", "|---|---|---|---|---|"]
    for r in proj["ranking"]["rows"]:
        lines.append(f"| {r['rank']} | {r['contract_id']} | {r['score']} | {r['relevance']} | {(r['reason'] or '').replace('|', '/')} |")
    (out_dir / "eval_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:16 + len(results)]))
    print(f"\nFull report: {out_dir / 'eval_report.md'}")


if __name__ == "__main__":
    main()
