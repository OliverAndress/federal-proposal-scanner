"""HTTP API + static UI. Run: python -m fps (or: uvicorn fps.app:app --reload)

Tenant isolation at the API edge: every request names its tenant in the X-Tenant header (standing in
for a real login). Projects, records and documents are only ever loaded through that tenant's store.
"""
from __future__ import annotations

import time
import traceback

from fastapi import Body, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, drafting, export, intake, llm, matching, projects, records, review
from .store import IsolationError, TenantStore, list_rfps, list_tenants, read_rfp

app = FastAPI(title="Federal Proposal Scanner (prototype)")
WEB = config.ROOT / "web"


@app.exception_handler(IsolationError)
async def _iso(_: Request, exc: IsolationError):
    return JSONResponse({"error": "Not found"}, status_code=404)  # don't reveal other tenants exist


@app.exception_handler(KeyError)
async def _key(_: Request, exc: KeyError):
    return JSONResponse({"error": f"Not found: {exc}"}, status_code=404)


@app.exception_handler(review.ReviewError)
async def _rev(_: Request, exc: review.ReviewError):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.exception_handler(llm.LLMError)
async def _llm(_: Request, exc: llm.LLMError):
    return JSONResponse({"error": str(exc)}, status_code=502)


@app.exception_handler(Exception)
async def _any(_: Request, exc: Exception):
    traceback.print_exc()
    return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


def _store(tenant: str | None) -> TenantStore:
    if not tenant:
        raise HTTPException(401, "Missing X-Tenant header")
    return TenantStore(tenant)


USER = {"meridian": "Dana Whitfield", "northwind": "Sam Ortiz"}


def _who(store: TenantStore) -> str:
    return USER.get(store.tenant_id, "Proposal manager")


def _proj_view(proj: dict) -> dict:
    v = {k: v for k, v in proj.items() if k != "rfp_text"}
    v["gate"] = review.gate(proj) if proj.get("drafts") else None
    return v


# -- meta -------------------------------------------------------------------
@app.get("/api/meta")
def meta():
    return {"tenants": list_tenants(), "rfps": list_rfps(), "llm_mode": llm.mode(), "model": config.MODEL,
            "today": config.TODAY.isoformat(), "min_dwell_ms": config.MIN_DWELL_MS, "users": USER}


@app.get("/api/usage")
def usage(project_id: str | None = None, x_tenant: str | None = Header(None)):
    _store(x_tenant)
    return llm.usage_summary(project_id)


# -- library (between bids) -------------------------------------------------
@app.get("/api/library")
def library(x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    return {"tenant": s.tenant_id, "company": s.company_profile()[:1500], "records": records.cached_records(s)}


@app.post("/api/library/scan")
def scan(force: bool = False, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    t0 = time.time()
    recs = records.scan_library(s, force=force)
    return {"records": recs, "seconds": round(time.time() - t0, 1)}


@app.post("/api/library/{contract_id}/issues/{index}/resolve")
def resolve_issue(contract_id: str, index: int, body: dict = Body(...), x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    return records.resolve_issue(s, contract_id, index, body.get("note", ""), _who(s))


@app.post("/api/library/{contract_id}/followup")
def followup(contract_id: str, project_id: str | None = None, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    rfp = None
    if project_id:
        proj = projects.load(s.tenant_id, project_id)
        req = proj.get("requirements") or {}
        rfp = {"title": req.get("title"), "solicitation_number": req.get("solicitation_number"),
               "agency": req.get("agency"), "due_date": req.get("due_date"),
               "coverage_gaps": (proj.get("ranking") or {}).get("coverage_gaps", [])}
    return {"email": records.draft_followup(s, contract_id, _who(s), rfp)}


@app.get("/api/docs/{contract_id}/{filename}")
def get_doc(contract_id: str, filename: str, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    d = s.doc(contract_id, filename)
    return {"doc_id": d.doc_id, "kind": d.kind, "text": d.text}


@app.get("/api/search")
def search(q: str, x_tenant: str | None = Header(None)):
    from .index import get_index
    s = _store(x_tenant)
    return {"tenant": s.tenant_id, "hits": get_index(s).search(q, k=8)}


# -- projects ---------------------------------------------------------------
@app.get("/api/projects")
def list_projects(x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    return projects.list_for(s.tenant_id)


@app.post("/api/projects")
def create_project(body: dict = Body(...), x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    rfp_id = body.get("rfp_id")
    text = body.get("rfp_text") or read_rfp(rfp_id)
    proj = projects.create(s.tenant_id, rfp_id or "uploaded", text)
    projects.log(proj, "human", f"{_who(s)} started a past performance volume for {rfp_id or 'an uploaded RFP'}.")
    projects.save(proj)
    return _proj_view(proj)


@app.get("/api/projects/{pid}")
def get_project(pid: str, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    return _proj_view(projects.load(s.tenant_id, pid))


@app.get("/api/projects/{pid}/rfp")
def get_rfp_text(pid: str, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    return PlainTextResponse(projects.load(s.tenant_id, pid)["rfp_text"])


@app.post("/api/projects/{pid}/intake")
def run_intake(pid: str, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    proj["requirements"] = intake.extract_requirements(proj["rfp_text"], pid)
    proj["stage"] = "intake"
    r = proj["requirements"]
    projects.log(proj, "agent", f"Read the RFP: up to {r.get('max_references')} references, "
                                f"{r.get('recency_years')}-year recency, {len(r.get('scope_areas', []))} scope areas.")
    projects.save(proj)
    return _proj_view(proj)


@app.put("/api/projects/{pid}/requirements")
def save_requirements(pid: str, body: dict = Body(...), x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    req = proj["requirements"] or {}
    editable = {"max_references", "recency_cutoff", "recency_years", "min_total_value_usd", "min_annual_value_usd",
                "size_rule", "scope_areas", "required_fields", "page_limit_per_reference"}
    changed = [k for k in editable if k in body and body[k] != req.get(k)]
    for k in changed:
        req[k] = body[k]
    if body.get("confirm"):
        req["confirmed_by_human"] = {"by": _who(s), "at": time.time()}
    proj["requirements"] = req
    projects.log(proj, "human", f"{_who(s)} " + (f"edited {', '.join(changed)} and " if changed else "") +
                 ("confirmed the checklist." if body.get("confirm") else "saved the checklist."))
    projects.save(proj)
    return _proj_view(proj)


@app.post("/api/projects/{pid}/match")
def run_match(pid: str, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    if not (proj.get("requirements") or {}).get("confirmed_by_human"):
        raise HTTPException(400, "Confirm the requirements checklist first.")
    proj = matching.run_match(s, proj)
    projects.save(proj)
    return _proj_view(proj)


@app.put("/api/projects/{pid}/selection")
def set_selection(pid: str, body: dict = Body(...), x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    rows = {r["contract_id"]: r for r in (proj.get("ranking") or {}).get("rows", [])}
    sel = [c for c in body.get("selection", []) if c in rows]
    maxn = int((proj["requirements"] or {}).get("max_references") or 3)
    if len(sel) > maxn:
        raise HTTPException(400, f"The RFP allows at most {maxn} references.")
    bad = [c for c in sel if rows[c]["ineligible"]]
    if bad:
        raise HTTPException(400, f"{', '.join(bad)} doesn't meet the RFP's recency or size rules.")
    if sel != proj.get("selection"):
        projects.log(proj, "human", f"{_who(s)} chose {', '.join(sel) or 'no contracts'}.")
    proj["selection"] = sel
    proj["excluded"] = body.get("excluded", proj.get("excluded", {}))
    projects.save(proj)
    return _proj_view(proj)


@app.post("/api/projects/{pid}/draft")
def run_draft(pid: str, x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    proj = drafting.run_drafts(s, proj)
    projects.save(proj)
    return _proj_view(proj)


@app.post("/api/projects/{pid}/review")
def review_action(pid: str, body: dict = Body(...), x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    who, kind = _who(s), body.get("kind")
    if kind == "confirm_number":
        review.confirm_number(proj, body["claim_id"], body["raw"], int(body.get("dwell_ms") or 0), who)
    elif kind == "confirm_statement":
        review.confirm_statement(proj, body["claim_id"], int(body.get("dwell_ms") or 0), who)
    elif kind == "resolve_flag":
        review.resolve_flag(proj, body["claim_id"], int(body["flag_index"]), body["action"], who,
                            body.get("note", ""), body.get("new_text"))
    elif kind == "edit_claim":
        try:
            review.edit_claim(proj, body["claim_id"], body.get("new_text", ""), body.get("note", ""), who)
        except review.ReviewError:
            review.mark_stage(proj)
            projects.save(proj)  # the edit is kept; the error tells the reviewer what's still needed
            raise
    elif kind == "remove_claim":
        review.remove_claim(proj, body["claim_id"], who, body.get("note", ""))
    elif kind == "recheck_carried":
        review.recheck_carried(proj, body["claim_id"], who)
    elif kind == "set_contact":
        review.set_contact(proj, body["contract_id"], body.get("contact", ""), body.get("note", ""), who)
    elif kind == "ack_length":
        review.ack_length(proj, body["contract_id"], body.get("note", ""), who)
    elif kind == "resolve_contract_flag":
        review.resolve_contract_flag(proj, body["flag_id"], body["action"], who, body.get("note", ""))
    else:
        raise HTTPException(400, "unknown review action")
    review.mark_stage(proj)
    projects.save(proj)
    return _proj_view(proj)


@app.put("/api/projects/{pid}/checklist")
def set_checklist(pid: str, body: dict = Body(...), x_tenant: str | None = Header(None)):
    s = _store(x_tenant)
    proj = projects.load(s.tenant_id, pid)
    proj["checklist"] = {k: bool(body.get(k)) for k in ("refs", "consent", "sign")}
    projects.log(proj, "human", f"{_who(s)} updated the submission checklist.")
    projects.save(proj)
    return _proj_view(proj)


def _gate_or_403(proj: dict):
    g = review.gate(proj)
    if not g["ready"]:
        raise HTTPException(403, "Export is locked until every key number is confirmed and every flag is resolved.")


@app.get("/api/projects/{pid}/export.md")
def export_md(pid: str, tenant: str):
    proj = projects.load(TenantStore(tenant).tenant_id, pid)
    _gate_or_403(proj)
    return PlainTextResponse(export.markdown(proj), headers={"Content-Disposition": f'attachment; filename="past-performance-{pid}.md"'})


@app.get("/api/projects/{pid}/export.docx")
def export_docx(pid: str, tenant: str):
    proj = projects.load(TenantStore(tenant).tenant_id, pid)
    _gate_or_403(proj)
    return Response(export.docx_bytes(proj),
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="past-performance-{pid}.docx"'})


@app.get("/api/projects/{pid}/source-log.csv")
def export_log(pid: str, tenant: str):
    proj = projects.load(TenantStore(tenant).tenant_id, pid)
    _gate_or_403(proj)
    return PlainTextResponse(export.source_log_csv(proj), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="source-log-{pid}.csv"'})


# -- static UI --------------------------------------------------------------
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
