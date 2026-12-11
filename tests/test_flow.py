"""End-to-end plumbing test in offline stub mode (no API key, no real inferences).

Run:  FPS_LLM=fake python -m pytest -q tests/
It checks the pipeline wiring, tenant isolation, the review gate and exports — not model quality.
Model quality is measured by scripts/evaluate.py against the planted traps, with a real API key.
"""
import os
import shutil
import tempfile

os.environ["FPS_LLM"] = "fake"
_tmp = tempfile.mkdtemp()
os.environ["FPS_STATE_DIR"] = os.path.join(_tmp, "state")
os.environ["FPS_CACHE_DIR"] = os.path.join(_tmp, "cache")
os.environ["FPS_MIN_DWELL_MS"] = "1200"

from fastapi.testclient import TestClient  # noqa: E402

from fps import grounding  # noqa: E402
from fps.app import app  # noqa: E402

c = TestClient(app)
M = {"X-Tenant": "meridian"}
N = {"X-Tenant": "northwind"}


def test_grounding_numbers():
    n = grounding.key_numbers("availability of 99.99% on a $9.4M contract")
    assert {x["raw"] for x in n} >= {"99.99%", "$9.4M"}
    assert not grounding.number_supported(n[0], "platform availability 99.95% for June")
    money = [x for x in n if x["money"]][0]
    assert grounding.number_supported(money, "Total contract value $9,400,000")
    assert grounding.quote_in_doc("RCP  production platform availability", "| RCP production platform availability |")


def test_tenant_isolation():
    # Unknown / other tenants look like "not found", and search never crosses tenants.
    assert c.get("/api/library", headers={"X-Tenant": "nope"}).status_code == 404
    assert c.get("/api/docs/c01-fba-helpdesk-mod/contract.md", headers=N).status_code == 404
    assert c.get("/api/docs/../meridian/contract.md", headers=N).status_code in (404, 422)
    hits = c.get("/api/search", params={"q": "BLUEHERON fraud referrals"}, headers=M).json()["hits"]
    assert all(h["contract_id"].startswith("c") for h in hits)
    assert not any("1,284 fraud referrals" in h["text"] for h in hits)


def test_full_flow():
    r = c.post("/api/library/scan", headers=M)
    assert r.status_code == 200, r.text
    recs = c.get("/api/library", headers=M).json()["records"]
    assert all(x["health"] != "not_scanned" for x in recs)
    c03 = next(x for x in recs if x["contract_id"] == "c03-orhp-itsm-small")
    assert any(i["type"] == "missing_cpars" for i in c03["issues"])
    c04 = next(x for x in recs if x["contract_id"] == "c04-dva-servicedesk-legacy")
    assert any(i["type"] == "stale_record" for i in c04["issues"])

    p = c.post("/api/projects", json={"rfp_id": "FBA-27-R-0012"}, headers=M).json()
    pid = p["id"]
    # Another tenant can't open it.
    assert c.get(f"/api/projects/{pid}", headers=N).status_code == 404
    # Can't search before a human confirms the checklist.
    c.post(f"/api/projects/{pid}/intake", headers=M)
    assert c.post(f"/api/projects/{pid}/match", headers=M).status_code == 400
    c.put(f"/api/projects/{pid}/requirements", json={"confirm": True}, headers=M)
    p = c.post(f"/api/projects/{pid}/match", headers=M).json()
    rows = {r["contract_id"]: r for r in p["ranking"]["rows"]}
    assert rows["c04-dva-servicedesk-legacy"]["ineligible"], "out-of-recency contract must be ineligible"
    assert rows["c03-orhp-itsm-small"]["ineligible"], "below-size contract must be ineligible"
    assert "c04-dva-servicedesk-legacy" not in p["selection"]
    # Selecting an ineligible contract is refused.
    assert c.put(f"/api/projects/{pid}/selection", json={"selection": ["c04-dva-servicedesk-legacy"]}, headers=M).status_code == 400
    c.put(f"/api/projects/{pid}/selection", json={"selection": ["c01-fba-helpdesk-mod", "c06-fba-fedramp-ato"]}, headers=M)
    p = c.post(f"/api/projects/{pid}/draft", headers=M).json()
    g = p["gate"]
    assert not g["ready"]
    # The stub writes one deliberately unsourced sentence per reference; it must be flagged.
    assert any(f["type"] == "unsourced" for f in g["flags_open"])
    # Export is locked.
    assert c.get(f"/api/projects/{pid}/export.md", params={"tenant": "meridian"}).status_code == 403

    # Too-fast confirmation is rejected.
    if g["numbers_pending"]:
        n = next(x for x in g["numbers_pending"] if x["supported"])
        r = c.post(f"/api/projects/{pid}/review", headers=M,
                   json={"kind": "confirm_number", "claim_id": n["claim_id"], "raw": n["raw"], "dwell_ms": 100})
        assert r.status_code == 400
    # Placeholders can't be overridden.
    for f in g["flags_open"]:
        if f["type"] == "needs_input":
            r = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "resolve_flag", "claim_id": f["claim_id"],
                       "flag_index": f["flag_index"], "action": "override", "note": "looks fine to me ok"})
            assert r.status_code == 400

    # Work the whole queue like a careful reviewer.
    for _ in range(200):
        g = c.get(f"/api/projects/{pid}", headers=M).json()["gate"]
        if g["ready"]:
            break
        if g["required_open"]:
            q = g["required_open"][0]
            if q["type"] == "required_poc":
                bad = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "set_contact", "contract_id": q["contract_id"],
                             "contact": "To be provided", "note": "Waiting on contracts team"})
                assert bad.status_code == 400, "a contact without email and phone must be refused"
                r = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "set_contact", "contract_id": q["contract_id"],
                           "contact": "Jane Roe, COR, jane.roe@agency.example.gov, 202-555-0188",
                           "note": "Confirmed by phone with Contracts on 12/10."})
            else:
                r = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "ack_length", "contract_id": q["contract_id"],
                           "note": "Fits on one page in Word."})
        elif g["contract_flags_open"]:
            f = g["contract_flags_open"][0]
            r = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "resolve_contract_flag", "flag_id": f["id"],
                       "action": "acknowledge", "note": "Called the program manager; updated contact on file."})
        elif g["flags_open"]:
            f = g["flags_open"][0]
            r = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "resolve_flag", "claim_id": f["claim_id"],
                       "flag_index": f["flag_index"], "action": "remove"})
        else:
            n = g["numbers_pending"][0]
            r = c.post(f"/api/projects/{pid}/review", headers=M, json={"kind": "confirm_number", "claim_id": n["claim_id"],
                       "raw": n["raw"], "dwell_ms": 3000})
        assert r.status_code == 200, r.text
    assert g["ready"]
    md = c.get(f"/api/projects/{pid}/export.md", params={"tenant": "meridian"})
    assert md.status_code == 200 and "Past Performance" in md.text
    assert "jane.roe@agency.example.gov" in md.text
    dx = c.get(f"/api/projects/{pid}/export.docx", params={"tenant": "meridian"})
    assert dx.status_code == 200
    import io as _io
    from docx import Document
    doc = Document(_io.BytesIO(dx.content))
    body = "\n".join(p.text for p in doc.paragraphs)
    assert "Source log" not in body and "####" not in body and "**" not in body
    assert "DRAFT FOR INTERNAL REVIEW" in doc.sections[0].header.paragraphs[0].text  # checklist not done yet
    c.put(f"/api/projects/{pid}/checklist", json={"refs": True, "consent": True, "sign": True}, headers=M)
    doc = Document(_io.BytesIO(c.get(f"/api/projects/{pid}/export.docx", params={"tenant": "meridian"}).content))
    assert "DRAFT" not in doc.sections[0].header.paragraphs[0].text
    log = c.get(f"/api/projects/{pid}/source-log.csv", params={"tenant": "meridian"}).text
    assert "statement" in log.splitlines()[0]
    # Export with the wrong tenant fails.
    assert c.get(f"/api/projects/{pid}/export.md", params={"tenant": "northwind"}).status_code == 404


def teardown_module():
    shutil.rmtree(_tmp, ignore_errors=True)


def test_checker_catches_proposal_claims_without_the_model():
    """Code-side checks on c02 (99.99% vs 99.95%) and c10 (MTTD only in an old proposal), given honest extractions."""
    from fps.records import _verify
    from fps.store import TenantStore
    s = TenantStore("meridian")
    c02 = s.contract("c02-ntra-govcloud")
    rec = {"issues": [], "pop_end": "2027-02-28", "reference_contact": {}, "metrics": [
        {"name": "platform availability", "value": "99.95%", "source_doc": "c02-ntra-govcloud/status_report_2025-06.md",
         "quote": "RCP production platform availability (month) | ≥ 99.9% | 99.95% | Met"},
        {"name": "platform availability", "value": "99.99%", "source_doc": "c02-ntra-govcloud/prior_proposal_writeup.md",
         "quote": "| RCP production platform availability | 99.9% | 99.99% |"}]}
    out = _verify(rec, c02)
    assert any(i["type"] == "conflict" and i["severity"] == "blocking" for i in out["issues"]), out["issues"]
    c10 = s.contract("c10-orhp-soc-ops")
    prior = c10.doc("prior_proposal_writeup.md").text
    line = next(l for l in prior.splitlines() if "60%" in l)
    import re
    q = re.search(r"[^.|*]*60%[^.|*]*", line).group(0).strip()
    rec = {"issues": [], "pop_end": "2027-01-31", "reference_contact": {}, "metrics": [
        {"name": "mean time to detect reduction", "value": "60%", "source_doc": "c10-orhp-soc-ops/prior_proposal_writeup.md", "quote": q}]}
    out = _verify(rec, c10)
    assert any(i["type"] == "unsupported_claim" for i in out["issues"]), out["issues"]
    # A made-up quote is never trusted.
    rec = {"issues": [], "pop_end": "2027-01-31", "reference_contact": {}, "metrics": [
        {"name": "csat", "value": "4.9", "source_doc": "c10-orhp-soc-ops/contract.md", "quote": "customer satisfaction of 4.9 out of 5"}]}
    out = _verify(rec, c10)
    assert any(i["type"] == "unverified_fact" for i in out["issues"])


def test_headings_split_from_placeholders_and_ratings_checked():
    from fps import drafting
    resp = {"content": [{"type": "text", "text": "### T\n\n**Point of contact:** [NEEDS INPUT: current COR]\n\n#### Key results\n\n- "},
                        {"type": "text", "text": "Quality was rated Marginal.", "citations": [{"cited_text": "Quality: Very Good",
                         "document_index": 0, "start_char_index": 0, "end_char_index": 18}]}]}
    cl = drafting._claims_from(resp, [{"doc_id": "c/cpars_2024.md", "kind": "cpars"}], "c", ["Quality: Very Good"])
    ph = [x for x in cl if any(f["type"] == "needs_input" for f in x["flags"])]
    assert len(ph) == 1 and "####" not in ph[0]["text"] and "Point of contact" not in ph[0]["text"]
    rating = next(x for x in cl if "Marginal" in x["text"])
    assert any(f["type"] == "number_not_in_source" for f in rating["flags"]), "a rating not in the CPARS must be flagged"


def test_selective_quote_flagged():
    from fps import drafting
    src = "Rated Very Good because outages traced to configuration errors; the contractor has since added those checks."
    end = src.index(";")
    resp = {"content": [{"type": "text", "text": "Outages traced to configuration errors.", "citations": [{"cited_text": src[:end],
             "document_index": 0, "start_char_index": 0, "end_char_index": end}]}]}
    cl = drafting._claims_from(resp, [{"doc_id": "c/cpars.md", "kind": "cpars"}], "c", [src])
    assert any(f["type"] == "left_out_context" for f in cl[0]["flags"])


def test_placeholder_split_across_cited_blocks_is_one_statement():
    from fps import drafting, review
    src = "Mr. Okafor retired in July 2025. No successor COR was ever designated."
    cite = lambda a, b: [{"cited_text": src[a:b], "document_index": 0, "start_char_index": a, "end_char_index": b}]
    resp = {"content": [{"type": "text", "text": "### T\n\n**Point of contact:** [NEEDS INPUT: current point of contact. The COR on file, "},
                        {"type": "text", "text": "retired in July 2025", "citations": cite(0, 32)},
                        {"type": "text", "text": ", and "},
                        {"type": "text", "text": "no successor COR was ever designated", "citations": cite(33, len(src))},
                        {"type": "text", "text": ".]\n\n#### Key results\n\n"},
                        {"type": "text", "text": "The work finished on time.", "citations": cite(0, 32)}]}
    cl = drafting._claims_from(resp, [{"doc_id": "c/notes.md", "kind": "notes"}], "c", [src])
    ph = [x for x in cl if x["flags"]]
    assert len(ph) == 1 and ph[0]["text"].endswith(".]") and [f["type"] for f in ph[0]["flags"]] == ["needs_input"]
    proj = {"drafts": {"c": {"contract_id": "c", "claims": cl, "contract_flags": []}}, "draft_order": ["c"], "review_log": [], "activity": []}
    review.set_contact(proj, "c", "Jane Roe, COR, jane.roe@agency.example.gov, 202-555-0100", "Confirmed by phone with Contracts on 12/9", "Dana")
    text = review.final_text(proj["drafts"]["c"])
    assert "designated" not in text and "]" not in text and "#### Key results" in text and "jane.roe@" in text


def test_fix_in_next_sentence_only_flagged_if_the_draft_never_states_it():
    from fps import drafting
    src = "Change success exceeded its requirement in every month. Outages traced to configuration errors; the contractor has since added those checks."
    end = src.index(". ") + 2
    cite = lambda a, b: [{"cited_text": src[a:b], "document_index": 0, "start_char_index": a, "end_char_index": b}]
    good = {"type": "text", "text": "Change success exceeded its requirement in every month.", "citations": cite(0, end)}
    meta = [{"doc_id": "c/cpars.md", "kind": "cpars"}]
    cl = drafting._claims_from({"content": [good]}, meta, "c", [src])
    assert any(f["type"] == "left_out_context" for f in cl[0]["flags"])
    both = {"content": [good, {"type": "text", "text": " "}, {"type": "text", "citations": cite(end, len(src)),
            "text": "Outages traced to configuration errors; the contractor has since added those checks."}]}
    cl = drafting._claims_from(both, meta, "c", [src])
    assert not any(f for x in cl for f in x["flags"]), "the fix is stated two sentences later, so nothing was left out"


def test_cut_statement_brings_a_long_reference_under_the_page_limit():
    from fps import review
    long = " ".join(["word"] * 300) + "."
    mk = lambda i, t, s=False: {"id": f"c:{i}", "contract_id": "c", "text": t, "citations": [], "structure": s, "flags": [],
                                "numbers": [], "status": "open", "removed": False}
    d = {"contract_id": "c", "contract_flags": [], "claims": [mk(0, "### T\n", True), mk(1, "a@b.gov 202-555-0100 " + long), mk(2, long)]}
    proj = {"drafts": {"c": d}, "draft_order": ["c"], "review_log": [], "activity": []}
    assert [r["type"] for r in review.gate(proj)["required_open"]] == ["too_long"]
    review.remove_claim(proj, "c:2", "Dana")
    assert review.gate(proj)["required_open"] == [] and proj["review_log"][-1]["action"] == "remove_statement"
    try:
        review.remove_claim(proj, "c:0", "Dana")
        assert False, "headings can't be cut"
    except review.ReviewError:
        pass


def test_review_memory_carries_only_unchanged_sources(tmp_path, monkeypatch):
    """A confirmed figure carries to the next volume only if its source document is unchanged."""
    import copy
    import shutil as _sh
    from fps import config, memory, review
    from fps.store import TenantStore
    # Work on a private copy of the data so we can change a document.
    data = tmp_path / "data"
    _sh.copytree(config.DATA_DIR, data)
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "TENANTS_DIR", data / "tenants")
    monkeypatch.setattr(config, "STATE_DIR", tmp_path / "state")
    store = TenantStore("meridian")
    doc = store.doc("c02-ntra-govcloud", "status_report_2025-06.md")
    cited = next(l for l in doc.text.splitlines() if "99.95%" in l)
    claim = {"id": "c02-ntra-govcloud:5", "contract_id": "c02-ntra-govcloud", "text": "Availability was 99.95% in June 2025. ",
             "citations": [{"doc_id": doc.doc_id, "kind": "status_report", "cited_text": cited}], "structure": False,
             "flags": [], "numbers": [{"raw": "99.95%", "value": 99.95, "supported": True, "confirmed": None}],
             "status": "open", "removed": False}
    p1 = {"id": "p1", "tenant_id": "meridian", "rfp_id": "A", "requirements": {"solicitation_number": "RFP-A"},
          "drafts": {"c02-ntra-govcloud": {"contract_id": "c02-ntra-govcloud", "claims": [claim], "contract_flags": []}},
          "draft_order": ["c02-ntra-govcloud"], "review_log": [], "activity": []}
    review.confirm_statement(p1, claim["id"], 5000, "Dana")
    # Volume 2, same statement and unchanged source: carried, labeled with who and which RFP.
    d2 = {"contract_id": "c02-ntra-govcloud", "claims": [copy.deepcopy(claim)], "contract_flags": []}
    d2["claims"][0]["numbers"][0]["confirmed"] = None
    p2 = {"id": "p2", "tenant_id": "meridian", "rfp_id": "B", "requirements": {}, "drafts": {"c02-ntra-govcloud": d2},
          "draft_order": ["c02-ntra-govcloud"], "review_log": [], "activity": []}
    memory.apply(store, p2, d2)
    n = d2["claims"][0]["numbers"][0]
    assert n["confirmed"] and n["confirmed"]["carried"] and n["confirmed"]["rfp"] == "RFP-A" and n["confirmed"]["by"] == "Dana"
    # The reviewer can send it back for a fresh check.
    review.recheck_carried(p2, claim["id"], "Dana")
    assert d2["claims"][0]["numbers"][0]["confirmed"] is None
    # Re-confirm, then change the source document: the next volume must check it fresh.
    review.confirm_statement(p2, claim["id"], 5000, "Dana")
    (data / "tenants/meridian/contracts/c02-ntra-govcloud/status_report_2025-06.md").write_text(doc.text + "\nCorrection appended.\n")
    d3 = {"contract_id": "c02-ntra-govcloud", "claims": [copy.deepcopy(claim)], "contract_flags": []}
    d3["claims"][0]["numbers"][0]["confirmed"] = None
    d3["claims"][0].pop("carried", None)
    memory.apply(TenantStore("meridian"), p2, d3)
    assert d3["claims"][0]["numbers"][0]["confirmed"] is None, "a changed source must never carry a confirmation"
    # Another company never sees Meridian's memory.
    assert memory.summary("northwind")["figures"] == 0


def test_review_memory_is_bound_to_wording_tenant_and_age(tmp_path, monkeypatch):
    """A carried confirmation must mean the same thing: same wording around the figure, a passage that
    contains it, same company. Attested text is never remembered as a figure; contacts expire."""
    import copy
    import shutil as _sh
    import time as _t
    from fps import config, memory, review
    from fps.store import TenantStore
    data = tmp_path / "data"
    _sh.copytree(config.DATA_DIR, data)
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "TENANTS_DIR", data / "tenants")
    monkeypatch.setattr(config, "STATE_DIR", tmp_path / "state")
    cid = "c01-fba-helpdesk-mod"
    store = TenantStore("meridian")
    cp = store.doc(cid, "cpars_2025.md")

    def claim(i, text, nums, cited=cp.text, doc=cp, kind="cpars"):
        return {"id": f"{cid}:{i}", "contract_id": cid, "text": text, "structure": False, "flags": [], "status": "open",
                "removed": False, "citations": [{"doc_id": doc.doc_id, "kind": kind, "cited_text": cited}],
                "numbers": [{"raw": r, "value": v, "supported": True, "confirmed": None, **({"kind": "rating"} if v is None else {})}
                            for r, v in nums]}

    def proj(pid, sol, claims, tenant="meridian", flags=()):
        return {"id": pid, "tenant_id": tenant, "rfp_id": pid, "requirements": {"solicitation_number": sol},
                "drafts": {cid: {"contract_id": cid, "claims": claims, "contract_flags": list(flags)}},
                "draft_order": [cid], "review_log": [], "activity": []}

    ratings = [("Exceptional", None), ("Very Good", None)]
    v1 = [claim(1, "Current ratings: Quality: Exceptional; Schedule: Very Good; Cost Control: Very Good. ", ratings),
          claim(2, "First-contact resolution averaged 79 percent against a requirement of 72 percent. ", [("79 percent", 79.0)])]
    issue = {"id": f"{cid}:issue0", "type": "missing_cpars", "severity": "blocking", "text": "No CPARS for option year 2."}
    p1 = proj("p1", "RFP-A", v1, flags=[copy.deepcopy(issue)])
    for c in v1:
        review.confirm_statement(p1, c["id"], 5000, "Dana")
    review.resolve_contract_flag(p1, issue["id"], "acknowledge", "Dana", "Called the COR; CPARS is due in March.")

    same = claim(1, "Current ratings: Quality: Exceptional; Schedule: Very Good; Cost Control: Very Good. ", ratings)
    swapped = claim(2, "Current ratings: Quality: Very Good; Schedule: Exceptional; Cost Control: Very Good. ", ratings)
    other_metric = claim(3, "Overall SLA attainment averaged 79 percent against a requirement of 72 percent. ", [("79 percent", 79.0)])
    elsewhere = claim(4, "First-contact resolution averaged 79 percent against a requirement of 72 percent. ", [("79 percent", 79.0)],
                      cited="The assessing official recommends the contractor.")  # passage doesn't contain the figure
    flagged = claim(5, "First-contact resolution averaged 79 percent against a requirement of 72 percent. ", [("79 percent", 79.0)])
    flagged["flags"] = [{"type": "left_out_context", "severity": "blocking", "text": "x"}]
    p2 = proj("p2", "RFP-B", [same, swapped, other_metric, elsewhere, flagged], flags=[copy.deepcopy(issue)])
    counts = memory.apply(store, p2, p2["drafts"][cid])
    assert same.get("carried") and same["carried"]["rfp"] == "RFP-A" and all(n["confirmed"]["carried"] for n in same["numbers"])
    for c in (swapped, other_metric, elsewhere, flagged):
        assert not c.get("carried") and not any(n["confirmed"] for n in c["numbers"]), c["text"]
    assert counts["checks"] == 1 and counts["issues"] == 1 and p2["drafts"][cid]["contract_flags"][0]["resolved"]["carried"]
    assert len(review.gate(p2)["numbers_pending"]) == 2 + 1 + 1 + 1  # everything else is still in the queue

    # Editing a carried statement drops the carried confirmation: the new wording is checked fresh.
    try:
        review.edit_claim(p2, same["id"], "Current ratings: Quality: Exceptional; Schedule: Very Good.", "", "Dana")
    except review.ReviewError:
        pass
    assert not same.get("carried") and not any(n["confirmed"] for n in same["numbers"])

    # A record-issue decision carries only while the contract's files are unchanged.
    (data / f"tenants/meridian/contracts/{cid}/cpars_2025.md").write_text(cp.text + "\nAddendum.\n")
    p3 = proj("p3", "RFP-C", [], flags=[copy.deepcopy(issue)])
    assert memory.apply(TenantStore("meridian"), p3, p3["drafts"][cid])["issues"] == 0

    # Another company gets nothing, even for an identical statement and contract id.
    monkeypatch.setattr(memory, "doc_fingerprint", lambda s, d: "same")
    px = proj("px", "RFP-X", [claim(1, v1[1]["text"], [("79 percent", 79.0)])], tenant="northwind")
    assert memory.apply(TenantStore("northwind"), px, px["drafts"][cid])["checks"] == 0
    monkeypatch.undo()
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "TENANTS_DIR", data / "tenants")
    monkeypatch.setattr(config, "STATE_DIR", tmp_path / "state")

    # A reviewer-typed contact is remembered as a contact, never as a source-backed figure, and expires.
    before = memory.summary("meridian")["figures"]
    pc = proj("pc", "RFP-A", [claim(1, "Plain statement. ", [])])
    pc["requirements"]["required_fields"] = ["name, title, email, phone"]
    review.set_contact(pc, cid, "Jo Park, COR, jo.park@agency.example.gov, 202-555-0147", "Confirmed by phone today.", "Dana")
    assert memory.summary("meridian") == {"figures": before, "contacts": 1, "issues": 1}
    pd = proj("pd", "RFP-D", [claim(1, "Plain statement. ", [])])
    pd["requirements"]["required_fields"] = ["name, title, email, phone"]
    assert memory.apply(TenantStore("meridian"), pd, pd["drafts"][cid])["contacts"] == 1
    assert any((c.get("attested") or {}).get("carried") for c in pd["drafts"][cid]["claims"])
    mem = memory._load("meridian")
    mem["contacts"][cid]["at"] = _t.time() - 91 * 86400
    memory._save("meridian", mem)
    pe = proj("pe", "RFP-E", [claim(1, "Plain statement. ", [])])
    pe["requirements"]["required_fields"] = ["name, title, email, phone"]
    assert memory.apply(TenantStore("meridian"), pe, pe["drafts"][cid])["contacts"] == 0
    assert review.gate(pe)["required_open"], "an expired contact must be asked for again"

    # A remembered contact with no email can't satisfy an RFP that requires one (and must not break drafting).
    mem["contacts"][cid] = {"contact": "Jo Park, COR, 202-555-0147", "note": "by phone", "by": "Dana", "at": _t.time(), "rfp": "H"}
    memory._save("meridian", mem)
    pf = proj("pf", "RFP-F", [claim(1, "Plain statement. ", [])])
    pf["requirements"]["required_fields"] = ["name, title, email, phone"]
    assert memory.apply(TenantStore("meridian"), pf, pf["drafts"][cid])["contacts"] == 0 and review.gate(pf)["required_open"]


def test_times_of_day_are_not_key_numbers():
    from fps.grounding import key_numbers
    assert key_numbers("Tier 1 support, 6:00 AM to 10:00 PM Eastern on business days.") == []
    assert [n["raw"] for n in key_numbers("Total: 30 users at 14 sites, 99.95% up")] == ["30", "14", "99.95%"]


def test_placeholder_does_not_swallow_the_next_field_label():
    from fps.drafting import _is_structure, _split_uncited
    head, label = _split_uncited(" [NEEDS INPUT: agency street address] **Contract type:** ")
    assert head.strip() == "[NEEDS INPUT: agency street address]" and _is_structure(label) and "Contract type" in label
    assert _split_uncited("Prime **Total value:** ") == ["Prime **Total value:** "]
