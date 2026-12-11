/* Federal Proposal Scanner — UI. Plain JS, no build step. */
"use strict";

const S = { meta: null, tenant: null, project: null, library: null, view: "library", busy: {}, reviewIdx: 0,
            selectedClaim: null, dwellStart: null, dwellKey: null, manual: {} };

// ---------------------------------------------------------------- helpers
const $ = (sel, el = document) => el.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (v) => { v = Number(v || 0); return v >= 1e6 ? `$${(v / 1e6).toFixed(1)}M` : v ? `$${v.toLocaleString()}` : "—"; };
const LABEL = {
  conflict: "Numbers disagree", stale_reference: "Contact out of date", partner_data: "Partner data needs consent",
  unsupported_claim: "Claim with no primary source", missing_cpars: "No CPARS on file", interim_cpars_only: "Only an interim CPARS", scope_caveat: "Scope or value caveat", marginal_rating: "Marginal CPARS rating",
  unverified_fact: "Couldn't verify a number", stale_record: "Too old for most RFPs", other: "Check this",
  unsourced: "No source", number_not_in_source: "Number not in source", self_reported: "Only in an old proposal",
  needs_input: "Missing information", required_poc: "Point of contact required", too_long: "Over one page", left_out_context: "Leaves out the fix", out_of_recency: "Outside recency window", below_size_threshold: "Below size threshold",
};
const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const md = (d) => { const m = /^(\d{4})-(\d{2})/.exec(d || ""); return m && MON[+m[2] - 1] ? `${MON[+m[2] - 1]} ${m[1]}` : esc(d || "?"); };
const period = (a, b) => `${md(a)} – ${md(b)}`;
const fmtDay = (t) => t ? new Date(t * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "";
const HEALTH = { ready: "Proposal-ready", check: "Usable, with notes", needs_attention: "Needs attention", not_scanned: "Not scanned" };

async function api(path, opts = {}) {
  const res = await fetch(path, { ...opts, headers: { "Content-Type": "application/json", "X-Tenant": S.tenant, ...(opts.headers || {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined });
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("json") ? await res.json() : await res.text();
  if (!res.ok) throw new Error((data && (data.error || data.detail)) || `Request failed (${res.status})`);
  return data;
}

function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "show" + (err ? " err" : "");
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.className = err ? "err" : ""), err ? 5000 : 2600);
}

// Keep what the person typed when the screen re-renders to show a spinner.
function snapshotInputs() {
  const v = {};
  $("#main").querySelectorAll("input[id], textarea[id], select[id]").forEach((el) => { v[el.id] = el.type === "checkbox" ? el.checked : el.value; });
  return v;
}
function restoreInputs(v) {
  for (const [id, val] of Object.entries(v)) { const el = document.getElementById(id); if (!el) continue; if (el.type === "checkbox") el.checked = val; else el.value = val; }
}

async function run(key, fn) {
  if (S.busy[key]) return;
  const typed = snapshotInputs();
  S.busy[key] = true; render(); restoreInputs(typed);
  try { await fn(); } catch (e) { toast(e.message, true); console.error(e); }
  finally { S.busy[key] = false; render(); }
}

const spin = (key, label, busyLabel, cls = "btn") =>
  S.busy[key] ? `<button class="${cls}" disabled><span class="spinner"></span>${esc(busyLabel)}</button>`
              : `<button class="${cls}" data-act="${key}">${esc(label)}</button>`;

// ---------------------------------------------------------------- boot
async function boot() {
  S.meta = await fetch("/api/meta").then((r) => r.json());
  if (S.meta.llm_mode === "fake") {
    const b = $("#mode-banner"); b.hidden = false; document.body.classList.add("has-banner");
    b.textContent = "Offline stub mode (FPS_LLM=fake): outputs are canned, not real model inferences. Don't record the demo in this mode.";
  }
  const sel = $("#tenant-select");
  sel.innerHTML = S.meta.tenants.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("");
  S.tenant = localStorage.getItem("fps.tenant") || S.meta.tenants[0]?.id;
  if (!S.meta.tenants.find((t) => t.id === S.tenant)) S.tenant = S.meta.tenants[0]?.id;
  sel.value = S.tenant;
  sel.onchange = async () => { S.tenant = sel.value; localStorage.setItem("fps.tenant", S.tenant); S.project = null; S.hits = null; S.q = ""; S.libOpen = S.matchOpen = S.selectedClaim = S.editing = S.overriding = null; clearSource(); await loadTenant(); location.hash = "#library"; };
  $("#project-select").onchange = async (e) => { if (e.target.value) await openProject(e.target.value); };
  $("#cost-btn").onclick = showUsage;
  window.addEventListener("hashchange", () => { S.view = (location.hash || "#library").slice(1); render(); });
  S.view = (location.hash || "#library").slice(1);
  await loadTenant();
}

async function loadTenant() {
  $("#user-name").textContent = `Signed in as ${S.meta.users[S.tenant] || "Proposal manager"}`;
  S.library = await api("/api/library");
  const projects = await api("/api/projects");
  const ps = $("#project-select");
  ps.innerHTML = projects.length ? projects.map((p) => `<option value="${p.id}">${esc(p.title)}</option>`).join("")
                                 : `<option value="">No volumes yet</option>`;
  const last = localStorage.getItem(`fps.project.${S.tenant}`);
  const pick = projects.find((p) => p.id === last) || projects[0];
  if (pick) { ps.value = pick.id; S.project = await api(`/api/projects/${pick.id}`); } else S.project = null;
  render();
}

async function openProject(id) {
  S.project = await api(`/api/projects/${id}`);
  localStorage.setItem(`fps.project.${S.tenant}`, id);
  $("#project-select").value = id; S.reviewIdx = 0; render();
}

function go(view) { location.hash = "#" + view; }

// ---------------------------------------------------------------- rendering
function render() {
  const P = S.project, req = P?.requirements;
  const reach = {
    library: true, intake: !!P, match: !!req?.confirmed_by_human, draft: !!P?.ranking,
    review: !!(P && Object.keys(P.drafts || {}).length), submit: !!(P && Object.keys(P.drafts || {}).length),
  };
  const done = { intake: !!req?.confirmed_by_human, match: !!P?.ranking && Object.keys(P?.drafts || {}).length > 0,
                 draft: Object.keys(P?.drafts || {}).length > 0, review: !!P?.gate?.ready, submit: false };
  if (!reach[S.view]) S.view = P ? (Object.keys(reach).reverse().find((k) => reach[k]) || "library") : "library";
  document.querySelectorAll("[data-view]").forEach((a) => {
    const v = a.dataset.view;
    a.classList.toggle("active", v === S.view);
    a.classList.toggle("locked", !reach[v]);
    a.classList.toggle("done", !!done[v] && v !== S.view);
  });
  const views = { library: viewLibrary, intake: viewIntake, match: viewMatch, draft: viewDraft, review: viewReview, submit: viewSubmit };
  $("#main").innerHTML = views[S.view]();
  renderActivity();
  bind();
}

function renderActivity() {
  const ev = (S.project?.activity || []).slice(-8).reverse();
  $("#activity").innerHTML = ev.length ? `<h4>What happened</h4>` + ev.map((e) =>
    `<div class="ev ${e.actor}"><span class="who">${e.actor === "agent" ? "Agent" : "You"}:</span> ${esc(e.text)}</div>`).join("") : "";
}

// ----- Library ------------------------------------------------------------
function viewLibrary() {
  const recs = S.library?.records || [];
  const scanned = recs.filter((r) => r.health !== "not_scanned");
  const count = (h) => recs.filter((r) => r.health === h).length;
  const company = (S.meta.tenants.find((t) => t.id === S.tenant) || {}).name;
  let html = `<h1>Contract library</h1>
  <p class="lede">${esc(company)}'s past contracts, checked between bids so they're ready when an RFP drops. The agent reads every status report,
  CPARS evaluation and old proposal, and flags anything that would weaken a reference.</p>`;
  if (!scanned.length) {
    return html + `<div class="empty"><p><strong>${recs.length} contracts on file haven't been checked yet.</strong><br>
      The first scan reads every document and builds a record for each contract. It takes a minute or two.</p>
      ${spin("scan", "Check all contracts", "Reading documents…")}</div>` + searchPanel(company);
  }
  html += `<div class="health">
    <div class="h-ready"><strong>${count("ready")}</strong>Proposal-ready</div>
    <div class="h-check"><strong>${count("check")}</strong>Usable, with notes</div>
    <div class="h-att"><strong>${count("needs_attention")}</strong>Need a decision before use</div></div>`;
  html += `<div class="row" style="margin-bottom:10px"><h2 style="margin:0">Contracts</h2><span class="spacer"></span>
    ${spin("rescan", "Re-check all", "Re-checking…", "btn secondary")}</div>
  <table class="grid"><thead><tr><th>Contract</th><th>Period</th><th class="num">Value</th><th>Status</th><th>Issues</th></tr></thead><tbody>`;
  for (const r of recs) {
    const open = (r.issues || []).filter((i) => !i.resolved);
    const expanded = S.libOpen === r.contract_id;
    html += `<tr class="expandable" data-lib="${r.contract_id}" aria-expanded="${expanded}">
      <td class="title-cell"><strong>${esc(r.title || r.contract_id)}</strong><span>${esc(r.customer_agency || "")}${r.role === "subcontractor" ? " · as subcontractor" : ""}</span></td>
      <td class="small" style="white-space:nowrap">${period(r.pop_start, r.pop_end)}</td>
      <td class="num">${money(r.total_value_usd)}</td>
      <td><span class="pill ${r.health}">${HEALTH[r.health] || r.health}</span></td>
      <td class="small">${[...new Set(open.map((i) => LABEL[i.type] || i.type))].map((l) => { const n = open.filter((i) => (LABEL[i.type] || i.type) === l).length; return esc(l) + (n > 1 ? ` (${n})` : ""); }).join(", ") || "—"}</td></tr>`;
    if (expanded) html += `<tr class="detail"><td colspan="5">${libDetail(r)}</td></tr>`;
  }
  html += `</tbody></table>`;
  html += `<h2>Start a past performance volume</h2><div class="panel"><div class="row">
    <select id="rfp-pick" aria-label="RFP">${S.meta.rfps.map((r) => `<option value="${r.id}">${esc(r.title)}</option>`).join("")}</select>
    ${spin("newproj", "Start volume", "Starting…")}</div>
    <p class="small muted" style="margin:8px 0 0">The RFP is the input; the agent reads its past performance rules in the next step.</p></div>`;
  html += searchPanel(company);
  return html;
}

function searchPanel(company) {
  let html = "";
  html += `<h2>Search this account's documents</h2><div class="panel"><div class="row">
    <input id="q" placeholder="e.g. GovCloud availability" style="flex:1;padding:8px 10px;border:1px solid var(--line);border-radius:6px" value="${esc(S.q || "")}">
    ${spin("search", "Search", "Searching…", "btn secondary")}</div>
    <p class="small muted" style="margin:8px 0 0">Each company's documents live in their own index. Searching here can never return another customer's files.</p>
    ${S.hits ? (S.hits.length ? `<div style="margin-top:10px">${S.hits.map((h) => quoteBtn(h.doc_id, h.text.slice(0, 220) + "…", h.text.slice(0, 120))).join("")}</div>`
                              : `<p class="small" style="margin-top:10px">No matches in ${esc(company)}'s documents.</p>`) : ""}</div>`;
  return html;
}

function libDetail(r) {
  const issues = r.issues || [];
  let h = `<p class="small" style="margin:0 0 8px">${esc(r.scope_summary || "")}</p>`;
  const staleContact = issues.some((i) => i.type === "stale_reference" && !i.resolved);
  if (r.reference_contact?.name) h += `<p class="small" style="margin:0 0 8px"><strong>Listed contact${staleContact ? ' <span style="color:var(--stop)">(out of date)</span>' : ""}:</strong> <span style="${staleContact ? "text-decoration:line-through" : ""}">${esc(r.reference_contact.name)}</span>${r.reference_contact.title ? ", " + esc(r.reference_contact.title) : ""} ${r.reference_contact.email ? "· " + esc(r.reference_contact.email) : ""}</p>`;
  if (!issues.length) h += `<p class="small"><span class="verified">✓ No problems found.</span> Every number on this record was found word-for-word in its source.</p>`;
  issues.forEach((i, idx) => {
    h += `<div class="issue ${i.severity}${i.resolved ? " resolved" : ""}"><div class="ihead"><span class="pill ${i.resolved ? "ready" : i.severity}">${i.resolved ? "Resolved" : i.severity === "blocking" ? "Decide" : "Note"}</span>${esc(LABEL[i.type] || i.type)}
      <span class="small muted">${i.source === "checker" ? "found by automatic check" : "found by agent"}</span></div>
      <p>${esc(i.description)}</p>
      ${(i.evidence || []).map((ev) => quoteBtn(ev.source_doc, ev.quote, ev.quote, ev.verified === false)).join("")}
      ${i.resolved ? `<p class="small muted">${esc(i.resolved.by)}: ${esc(i.resolved.note)}</p>` :
        `<div class="row" style="margin-top:6px"><button class="btn secondary" data-resolve-issue="${r.contract_id}|${idx}">Mark resolved</button></div>`}</div>`;
  });
  if (issues.some((i) => !i.resolved && ["stale_reference", "conflict", "missing_cpars", "interim_cpars_only", "unsupported_claim", "partner_data"].includes(i.type)))
    h += `<div class="row" style="margin-top:10px">${spin("followup:" + r.contract_id, "Draft a follow-up to the program manager", "Drafting…", "btn secondary")}
      <span class="small muted">You review and send it; the agent never emails anyone.</span></div>`;
  h += `<p class="small muted" style="margin-top:10px">Documents: ${(r.documents || []).map((d) => `<button class="linkish" data-doc="${d.doc_id}">${esc(d.doc_id.split("/")[1])}</button>`).join(", ")}</p>`;
  return h;
}

function quoteBtn(docId, text, highlight, bad = false) {
  return `<button class="quote${bad ? " bad" : ""}" data-doc="${esc(docId)}" data-hl="${esc(highlight || "")}">
    <span class="from">${esc(docId)}${bad ? " · quote not found in this document" : ""}</span>${esc(text)}</button>`;
}

// ----- Intake -------------------------------------------------------------
function viewIntake() {
  const P = S.project, r = P.requirements;
  let html = `<h1>Intake</h1><p class="lede">The agent reads the RFP's past performance instructions (Section L) and evaluation criteria (Section M)
    and turns them into a checklist. Each rule links to the RFP sentence it came from. Fix anything it misread, then confirm.</p>
    <div class="row" style="margin-bottom:14px"><button class="btn secondary" data-rfp="">View the full RFP</button></div>`;
  if (!r) return html + `<div class="empty"><p>The agent hasn't read this RFP yet.</p>${spin("intake", "Read the RFP", "Reading the RFP…")}</div>`;
  const q = Object.fromEntries((r.quote_checks || []).map((c) => [c.field, c]));
  const src = (k) => q[k] ? `<button class="linkish small" data-rfp="${esc(q[k].quote)}">source</button> ${q[k].verified ? `<span class="verified">✓ found in RFP</span>` : `<span class="unverified">quote not found — check this</span>`}` : "";
  const locked = !!r.confirmed_by_human;
  html += `<div class="panel"><h3 style="margin-top:0">${esc(r.solicitation_number)} — ${esc(r.title)}</h3>
    <p class="small muted" style="margin-top:0">${esc(r.agency || "")} · proposals due ${esc(r.due_date)}</p>
    <div class="check-grid">
      <label for="f-max">Max references</label><div><input id="f-max" type="number" min="1" max="10" value="${esc(r.max_references)}" ${locked ? "disabled" : ""}> ${src("max_references")}</div>
      <label for="f-cut">Ongoing, or completed on or after</label><div><input id="f-cut" type="date" value="${esc(r.recency_cutoff || "")}" ${locked ? "disabled" : ""}> ${src("recency")}
        <div class="small muted">${esc(r.recency_years)}-year recency window before the due date</div></div>
      <label for="f-tot">Minimum total value</label><div><input id="f-tot" type="number" step="100000" value="${esc(r.min_total_value_usd)}" ${locked ? "disabled" : ""}> ${src("size")}</div>
      <label for="f-ann">Minimum annual value</label><div><input id="f-ann" type="number" step="100000" value="${esc(r.min_annual_value_usd)}" ${locked ? "disabled" : ""}></div>
      <label for="f-rule">Size rule</label><div><select id="f-rule" ${locked ? "disabled" : ""}>${["either", "both", "total_only", "annual_only", "none"].map((x) =>
        `<option value="${x}" ${x === r.size_rule ? "selected" : ""}>${{ either: "Total OR annual threshold", both: "Both thresholds", total_only: "Total only", annual_only: "Annual only", none: "No size rule" }[x]}</option>`).join("")}</select></div>
      <label>Page limit</label><div style="padding-top:7px">${esc(r.page_limit_per_reference || "—")}</div>
    </div></div>
    <h2>Scope areas the agent will match against</h2>`;
  html += (r.scope_areas || []).map((a, i) => `<div class="area"><span class="aid">${esc(a.id)}</span>
      <input id="f-area-${i}" data-area="${i}" value="${esc(a.label)}" aria-label="Scope area ${esc(a.id)} label" ${locked ? "disabled" : ""}>
      <span>${a.verified ? `<span class="verified">✓</span>` : `<span class="unverified">?</span>`} <button class="linkish small" data-rfp="${esc(a.quote)}">source</button></span>
      <p>${esc(a.description)}</p></div>`).join("");
  html += `<h2>Each reference must include</h2><p class="small">${(r.required_fields || []).map(esc).join(" · ")}</p>`;
  if ((r.rules || []).length) html += `<h2>Other rules</h2>` + r.rules.map((x) => `<div class="issue"><p>${esc(x.text)}</p>${x.quote ? `<button class="quote" data-rfp="${esc(x.quote)}"><span class="from">RFP</span>${esc(x.quote)}</button>` : ""}</div>`).join("");
  html += `<h2>How it will be evaluated</h2><p class="small">${esc(r.evaluation)}</p>`;
  html += locked ? `<div class="note">Confirmed by ${esc(r.confirmed_by_human.by)}. <button class="linkish" data-act="gomatch">Go to search &amp; score</button></div>`
                 : `<div class="row" style="margin-top:20px">${spin("confirmreq", "Confirm checklist", "Saving…")}<span class="small muted">Nothing is searched until a person confirms the rules.</span></div>`;
  return html;
}

// ----- Match --------------------------------------------------------------
function viewMatch() {
  const P = S.project, R = P.ranking, req = P.requirements;
  let html = `<h1>Search &amp; score</h1><p class="lede">The agent searches this company's documents for each scope area, searches again where evidence
    is thin, and scores every contract on how closely the work matches. Recency and size are checked by code, and contract value is hidden from the agent
    so a big contract can't win on size alone.</p>`;
  if (!R) return html + `<div class="empty"><p>Ready to search ${S.library.records.length} contracts against ${req.scope_areas.length} scope areas.</p>${spin("match", "Find matching contracts", "Searching and scoring…")}</div>`;
  const areas = req.scope_areas, maxn = req.max_references;
  html += `<div class="panel"><strong>What the agent did</strong><ol class="trace">${R.trace.map((t) =>
    t.tool === "search_documents" ? `<li>Searched <code>${esc(t.query)}</code>${t.contract_id ? ` in ${esc(t.contract_id)}` : ""} → ${t.hits.length} passages</li>`
      : t.tool === "get_contract_record" ? `<li>Opened the record for ${esc(t.contract_id)}</li>` : `<li>Submitted scores for ${t.n} contracts</li>`).join("")}</ol></div>`;
  html += `<div class="note">${esc(R.bias_note)}</div>`;
  if ((R.coverage_gaps || []).length) html += `<div class="note warn"><strong>Gaps:</strong> ${R.coverage_gaps.map(esc).join(" ")}</div>`;
  html += `<div class="row" style="margin:18px 0 8px"><h2 style="margin:0">Pick up to ${maxn}</h2><span class="spacer"></span>
    <span class="small muted">${P.selection.length} of ${maxn} chosen</span>
</div>
  <table class="grid"><thead><tr><th></th><th>#</th><th>Contract</th><th>Match by scope area</th><th>Relevance</th><th class="num">Value</th></tr></thead><tbody>`;
  for (const row of R.rows) {
    const inel = row.ineligible.length > 0, chosen = P.selection.includes(row.contract_id), open = S.matchOpen === row.contract_id;
    const blocking = row.open_issues.filter((i) => i.severity === "blocking");
    html += `<tr class="expandable${inel ? " ineligible" : ""}" data-match="${row.contract_id}">
      <td><input type="checkbox" data-pick="${row.contract_id}" ${chosen ? "checked" : ""} ${inel ? "disabled" : ""} aria-label="Use ${esc(row.title)}"></td>
      <td>${row.rank}</td>
      <td class="title-cell"><strong>${esc(row.title)}</strong><span>${esc(row.customer_agency || "")} · ${period(row.pop_start, row.pop_end)}${row.role === "subcontractor" ? " · as subcontractor" : ""}</span>
        ${inel ? `<span style="color:var(--stop)">${row.ineligible.map((e) => esc(LABEL[e.type])).join(", ")}</span>` : ""}
        ${blocking.length ? `<span style="color:#7A5D00">${[...new Set(blocking.map((i) => LABEL[i.type] || i.type))].map(esc).join(", ")}</span>` : ""}
        ${row.same_agency_as_rfp ? `<span style="color:#7A5D00">Same agency as this RFP</span>` : ""}</td>
      <td><div class="dots">${areas.map((a) => { const v = row.area_scores?.[a.id] || 0;
        return `<span class="dot" title="${esc(a.label)}: ${v}/3">${esc(a.id)}<i>${[1, 2, 3].map((k) => `<s class="${k <= v ? "on" : ""}"></s>`).join("")}</i></span>`; }).join("")}</div></td>
      <td class="small">${esc(row.relevance)}</td><td class="num">${money(row.total_value_usd)}</td></tr>`;
    if (open) html += `<tr class="detail"><td></td><td colspan="5"><p style="margin:0 0 6px">${esc(row.reason)}</p>
      ${row.ineligible.map((e) => `<p class="small" style="color:var(--stop);margin:2px 0">${esc(e.text)}</p>`).join("")}
      ${(row.conditional || []).length ? `<p class="small" style="color:#7A5D00;margin:2px 0"><strong>Not pre-selected:</strong> fix this first or pick an alternate. ${esc(row.conditional[0])}</p>` : ""}
      ${row.same_agency_as_rfp ? `<p class="small" style="color:#7A5D00;margin:2px 0"><strong>Same agency as this RFP.</strong> While the solicitation is open, contact goes through the RFP's contracting officer only.</p>` : ""}
      ${row.open_issues.map((i) => `<p class="small" style="margin:2px 0"><span class="pill ${i.severity}">${esc(LABEL[i.type] || i.type)}</span> ${esc(i.description)}</p>`).join("")}
      ${row.evidence.map((e) => quoteBtn(e.doc_id, e.text.slice(0, 260) + "…", e.text.slice(0, 140))).join("") || `<p class="small muted">No evidence passages cited.</p>`}</td></tr>`;
  }
  html += `</tbody></table><p class="small muted">Click a row to see the agent's reasons and evidence. Add, remove or swap contracts freely; your choice is what gets drafted.</p>
    <div class="row" style="margin-top:14px">${spin("draft", `Draft ${P.selection.length} reference${P.selection.length === 1 ? "" : "s"}`, "Writing cited drafts…")}
    <span class="small muted">You chose: ${P.selection.map((x) => esc(R.rows.find((r) => r.contract_id === x)?.title || x)).join("; ") || "nothing yet"}</span></div>`;
  return html;
}

// ----- Draft --------------------------------------------------------------
function claimClass(c) {
  if (c.removed) return "removed";
  const open = c.flags.filter((f) => !f.resolved);
  if (open.some((f) => f.type === "unsourced")) return "unsourced";
  if (open.length) return "flagged";
  const done = c.numbers.every((n) => n.confirmed);
  if (c.attested) return "attested";
  if (c.carried) return "cited carried";
  return "cited" + (done ? " done" : "");
}

function renderDoc(d, refNo) {
  const docNums = {}; let k = 0;
  for (const c of d.claims) for (const ct of c.citations) if (!(ct.doc_id in docNums)) docNums[ct.doc_id] = ++k;
  // Build a string with sentinels around each claim, then do light Markdown.
  const parts = [];
  d.claims.forEach((c, i) => {
    const segs = c.text.split(/(\n+)/);
    for (const s of segs) {
      if (/^\n+$/.test(s) || c.structure || !s.trim()) { parts.push(esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*\*/g, "")); continue; }
      let inner = esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*\*/g, "");
      const sups = [...new Set(c.citations.map((ct) => docNums[ct.doc_id]))].map((n) => `<sup>${n}</sup>`).join("");
      parts.push(`\u0001${i}\u0002${inner}${sups}\u0003`);
    }
  });
  const flat = parts.join("");
  const html = flat.split(/\n\s*\n/).map((para) => {
    const lines = para.split("\n").filter((l) => l.replace(/[\u0001-\u0003\d]/g, "").trim() || /\u0001/.test(l));
    return lines.map((line) => {
      const plain = line.replace(/\u0001\d+\u0002|\u0003/g, "");
      const m = plain.match(/^\s*(#{2,4})\s/);
      if (m) { const lvl = m[1].length <= 3 ? "h3" : "h4"; return `<${lvl}>${line.replace(/#{2,4}\s/, "")}</${lvl}>`; }
      return `<p>${line}</p>`;
    }).join("");
  }).join("");
  const final = html.replace(/\u0001(\d+)\u0002/g, (_, i) => {
    const c = d.claims[+i];
    const tip = c.carried ? ` title="Confirmed by ${esc(c.carried.by)} on ${esc(fmtDay(c.carried.at))} for ${esc(c.carried.rfp)}; source unchanged"` : "";
    return `<span class="claim ${claimClass(c)}${S.selectedClaim === c.id ? " focus" : ""}" data-claim="${c.id}" tabindex="0"${tip}>`;
  }).replace(/\u0003/g, "</span>");
  return `<article class="doc"><div class="refno">Reference ${refNo}</div>${final}
    <p class="small" style="font-family:var(--sans);color:var(--ink-3);margin-top:18px">Sources: ${Object.entries(docNums).map(([doc, n]) =>
      `<sup>${n}</sup> <button class="linkish" data-doc="${esc(doc)}">${esc(doc.split("/")[1])}</button>`).join(" · ")}</p>
    ${d.agent_notes ? `<aside class="agent-notes"><strong>The agent's notes to you</strong> <span class="muted">(not part of the reference, never exported)</span>
      <ul>${d.agent_notes.split(/\n+/).map((l) => l.replace(/^\s*[-*•]\s*/, "").replace(/\*\*?/g, "").trim()).filter(Boolean).map((l) => `<li>${esc(l)}</li>`).join("")}</ul></aside>` : ""}</article>`;
}

function contractFlagsHtml(d) {
  return d.contract_flags.length ? `<div class="cflags">${d.contract_flags.map((f) =>
    `<div class="issue ${f.severity}${f.resolved ? " resolved" : ""}"><div class="ihead"><span class="pill ${f.resolved ? "ready" : f.severity}">${f.resolved ? (f.resolved.action === "not_used" ? "Not used here" : "Handled") : "Record issue"}</span>${esc(LABEL[f.type] || f.type)}</div><p>${esc(f.text)}</p>${f.resolved?.note ? `<p class="small muted">${esc(f.resolved.by === "agent" ? "Agent: " : f.resolved.by + ": ")}${esc(f.resolved.note)}</p>` : ""}</div>`).join("")}</div>` : "";
}

function viewDraft() {
  const P = S.project;
  let html = `<h1>Draft</h1><p class="lede">One narrative per chosen contract, written only from that contract's documents. Underlined text has a source:
    click it to see the exact passage. <span class="claim flagged">Highlighted</span> text needs a decision and <span class="claim unsourced">red</span> text has no source.</p>`;
  if (!Object.keys(P.drafts || {}).length) return html + `<div class="empty"><p>${P.selection.length} contracts chosen: ${P.selection.map(esc).join(", ")}</p>${spin("draft", "Write cited drafts", "Writing cited drafts…")}</div>`;
  const g = P.gate;
  html += `<div class="row" style="margin-bottom:16px"><button class="btn" data-act="goreview">Review ${queue().length} items</button>
    ${spin("redraft", "Redraft", "Redrafting…", "btn secondary")}<span class="small muted">Redrafting discards review decisions.</span></div>`;
  (P.draft_order || []).forEach((cid, i) => { const d = P.drafts[cid]; if (d) html += contractFlagsHtml(d) + renderDoc(d, i + 1); });
  return html;
}

// ----- Review -------------------------------------------------------------
const refNo = (cid) => (S.project.draft_order || []).indexOf(cid) + 1;
const itemCid = (x) => x.contract_id || (x.claim_id || x.id || "").split(":")[0];
function queue() {
  const g = S.project.gate; if (!g) return [];
  const open = g.contract_flags_open.filter((f) => !f.waiting), waiting = g.contract_flags_open.filter((f) => f.waiting);
  return [
    ...(g.required_open || []).map((r) => ({ kind: "required", ...r })),
    ...open.map((f) => ({ kind: "cflag", ...f })),
    ...g.flags_open.map((f) => ({ kind: "flag", ...f })),
    ...numberGroups(g.numbers_pending),
    ...waiting.map((f) => ({ kind: "cflag", ...f })),
  ];
}
// Numbers are checked one statement at a time: every figure in the statement is highlighted together
// against the passage it cites. Statements with an unsupported number wait behind their flag.
function numberGroups(pending) {
  const by = new Map();
  for (const n of pending) {
    if (!by.has(n.claim_id)) by.set(n.claim_id, { kind: "numbers", claim_id: n.claim_id, raws: [], blocked: false });
    const grp = by.get(n.claim_id); grp.raws.push(n.raw); if (!n.supported) grp.blocked = true;
  }
  return [...by.values()].filter((x) => !x.blocked);
}
const dwellFor = (n) => S.meta.min_dwell_ms + 300 * Math.max(0, n - 1);
// Table view: every pending check for each reference, with the cited passage beside it. Each row's Confirm
// unlocks only after that row has been on screen long enough. Still one decision per row; no "approve all".
function checkTable(items) {
  if (!items.length) return `<div class="focus-card"><p>No number or rating checks left. Flags and required items are in "One at a time".</p></div>`;
  const by = {};
  for (const it of items) { const cid = it.claim_id.split(":")[0]; (by[cid] = by[cid] || []).push(it); }
  return Object.entries(by).map(([cid, rows]) => `<h2>Reference ${refNo(cid)}: ${esc(S.project.drafts[cid].title)}</h2>
    <table class="grid checks"><thead><tr><th style="width:44%">Statement</th><th>What the source says</th><th style="width:120px"></th></tr></thead><tbody>
    ${rows.map((it) => { const c = findClaim(it.claim_id);
      const src = c.citations.map((ct) => `<div class="small muted">${esc(ct.doc_id.split("/")[1])}</div><div class="srcq">${withNums(`<mark id="hl">${esc(citedExcerpt(ct.cited_text, rowNums(it.raws)))}</mark>`, rowNums(it.raws)).replace(' id="hl"', "")}</div>`).join("");
      return `<tr data-row="${esc(c.id)}" data-n="${it.raws.length}"><td>${contextBefore(c)}<div style="font-family:var(--serif)">${markNumbers(c.text, it.raws)}</div></td><td>${src}</td>
        <td><button class="btn" data-rowconfirm="${esc(c.id)}" disabled style="width:100%">${it.raws.length === 1 ? "Confirm" : `Confirm ${it.raws.length}`}</button>
        <button class="linkish small" data-editclaim-table="${esc(c.id)}" style="margin-top:6px">Doesn't match</button></td></tr>`; }).join("")}
    </tbody></table>`).join("");
}

// The figures to look for in a source: "$18.4M" is also "18,400,000" in a contract table.
function rowNums(raws) {
  return raws.flatMap((r) => { const b = r.replace(/^\$/, "").replace(/\s?(million|M|%|percent)$/i, "");
    return /\d\s?(million|M)$/i.test(r) ? [b, Math.round(parseFloat(b.replace(/,/g, "")) * 1e6).toLocaleString("en-US")] : [b]; }).filter((x) => x.length > 1);
}
// A cited table can run to thousands of characters. Show the lines that carry the figures being checked,
// so the number is always in the row next to its Confirm button.
function citedExcerpt(text, nums) {
  const t = (text || "").replace(/\*\*/g, "");
  if (t.length <= 420) return t.replace(/\|/g, " · ");
  const hit = t.split("\n").filter((l) => nums.some((n) => l.includes(n)));
  return (hit.length ? "… " + hit.join(" … ").slice(0, 900) + " …" : t.slice(0, 420) + " …").replace(/\|/g, " · ");
}

function contextBefore(c) {
  // Short fragments ("100%") mean nothing alone: show the text that leads into them.
  if (c.text.trim().split(/\s+/).length > 10) return "";
  const d = S.project.drafts[c.contract_id], i = d.claims.findIndex((x) => x.id === c.id);
  let ctx = "";
  for (let j = i - 1; j >= 0 && ctx.length < 220; j--) { ctx = d.claims[j].text + ctx; if (/\n\s*\n/.test(d.claims[j].text)) break; }
  ctx = ctx.replace(/[#*]/g, "").replace(/\s+/g, " ").trim().slice(-220);
  return ctx ? `<p class="small muted" style="margin:10px 0 -6px">…${esc(ctx)}</p>` : "";
}
function markNumbers(text, raws) {
  let h = esc(text);
  const pats = [...raws].sort((a, b) => b.length - a.length).map((r) => esc(r).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!pats.length) return h;
  return h.replace(new RegExp(`(${pats.join("|")})`, "g"), '<span class="numchip">$1</span>');
}
const findClaim = (id) => S.project.drafts[id.split(":")[0]]?.claims.find((c) => c.id === id);

function viewReview() {
  const P = S.project, g = P.gate, q = queue();
  const total = g.statements, stats = g.review_stats;
  const claimsAll = Object.values(P.drafts).flatMap((d) => d.claims).filter((c) => !c.structure && !c.removed);
  const doneCount = claimsAll.filter((c) => c.numbers.length && c.numbers.every((n) => n.confirmed)).length
    + claimsAll.reduce((a, c) => a + c.flags.filter((f) => f.resolved && f.resolved.by !== "agent").length, 0)
    + Object.values(P.drafts).flatMap((d) => d.contract_flags).filter((f) => f.resolved && f.resolved.by !== "agent").length;
  const all = doneCount + q.length;
  let html = `<h1>Review</h1><p class="lede">Only the things that matter: required content, each record issue and flag, and the numbers and CPARS
    ratings in each statement, checked against their source. Plain cited statements don't need sign-off. There's no "approve all".</p>
    <div class="progress" aria-hidden="true"><span style="width:${all ? (100 * doneCount) / all : 100}%"></span></div>
    <div class="row small"><span>${doneCount} of ${all} items done · ${total} statements in ${Object.keys(P.drafts).length} references</span><span class="spacer"></span>
    <span class="stats">${stats.confirmations ? `Median ${stats.median_seconds}s per number${stats.fast_confirmations >= 3 ? ` · <span class="warn">${stats.fast_confirmations} very fast confirmations — slow down</span>` : ""}` : ""}</span></div>`;
  if (!q.length && !g.ready) return html + `<div class="focus-card"><div class="kind"><span class="pill blocking">Still locked</span></div>
    <p>${g.numbers_pending.length} number(s) aren't in their source and haven't been attested. Open the statement on the Draft page, then edit or remove it.</p></div>`;
  if (!q.length) return html + `<div class="focus-card"><div class="kind"><span class="pill ready">Done</span></div><p>Every key number is confirmed and every flag is resolved.</p>
    <button class="btn" data-act="gosubmit">Go to submit</button></div>`;
  const carriedClaims = Object.values(P.drafts).flatMap((d) => d.claims).filter((c) => c.carried && !c.removed);
  const carriedFlags = Object.values(P.drafts).flatMap((d) => d.contract_flags).filter((f) => f.resolved && f.resolved.carried);
  const carriedContacts = Object.values(P.drafts).flatMap((d) => d.claims).filter((c) => c.attested && c.attested.carried);
  const nCarried = carriedClaims.length + carriedFlags.length + carriedContacts.length;
  if (nCarried) {
    const rfps = [...new Set([...carriedClaims.map((c) => c.carried.rfp), ...carriedFlags.map((f) => f.resolved.rfp), ...carriedContacts.map((c) => c.attested.rfp)])].join(", ");
    html += `<div class="note carried-note"><strong>${nCarried} item${nCarried === 1 ? "" : "s"} carried over from ${esc(rfps)}</strong>, so this review is
      ${nCarried} item${nCarried === 1 ? "" : "s"} shorter. Same figures, in the same wording, from the same unchanged source files, already confirmed by a person.
      Anything new or changed is checked fresh. <button class="linkish" data-showcarried>${S.showCarried ? "Hide" : "Show"} them</button></div>`;
    if (S.showCarried) html += `<table class="grid" style="margin-bottom:12px"><thead><tr><th>Ref</th><th>Carried over</th><th>Confirmed by</th><th></th></tr></thead><tbody>
      ${carriedClaims.map((c) => `<tr><td>R${refNo(c.contract_id)}</td><td style="font-family:var(--serif)">${markNumbers(c.text, c.numbers.map((n) => n.raw))}</td>
        <td class="small">${esc(c.carried.by)}, ${esc(fmtDay(c.carried.at))}, for ${esc(c.carried.rfp)}</td>
        <td><button class="btn secondary" data-recheck="${esc(c.id)}" style="padding:4px 10px">Check again</button></td></tr>`).join("")}
      ${carriedFlags.map((f) => `<tr><td>R${refNo(f.id.split(":")[0])}</td><td>${esc(LABEL[f.type] || f.type)}: ${esc(f.resolved.note)}</td>
        <td class="small">${esc(f.resolved.by)}, ${esc(fmtDay(f.resolved.at))}, for ${esc(f.resolved.rfp)}</td><td></td></tr>`).join("")}
      ${carriedContacts.map((c) => `<tr><td>R${refNo(c.contract_id)}</td><td>Point of contact: ${esc(c.text)}</td>
        <td class="small">${esc(c.attested.by)}, ${esc(fmtDay(c.attested.at))}, for ${esc(c.attested.rfp)}</td><td></td></tr>`).join("")}
      </tbody></table>`;
  }
  const nChecks = q.filter((x) => x.kind === "numbers").length;
  html += `<div class="row" style="margin:14px 0 0"><span class="small muted">Number and rating checks:</span>
    <button class="btn ${S.tableView ? "secondary" : ""}" data-view-mode="one" style="padding:5px 12px">One at a time</button>
    <button class="btn ${S.tableView ? "" : "secondary"}" data-view-mode="table" style="padding:5px 12px">Table (${nChecks})</button></div>`;
  if (S.tableView) return html + checkTable(q.filter((x) => x.kind === "numbers"));
  if (S.reviewIdx >= q.length) S.reviewIdx = 0;
  const it = q[S.reviewIdx];
  html += `<div style="display:grid;grid-template-columns:minmax(0,1fr) 240px;gap:20px;align-items:start">${focusCard(it)}
    <div><h3 style="margin-top:18px">Queue</h3><ul class="queue">${q.map((x, i) => `<li class="${i === S.reviewIdx ? "cur" : ""}" data-qi="${i}">
      <span class="small muted" style="width:22px">R${refNo(itemCid(x))}</span>
      <span class="pill ${x.kind === "numbers" ? "neutral" : x.waiting ? "check" : x.severity === "warning" ? "warning" : "blocking"}">${x.kind === "numbers" ? "Check" : x.kind === "required" ? "Required" : x.waiting ? "Waiting" : "Flag"}</span>
      <span class="q-t">${esc(x.kind === "numbers" ? x.raws.join(", ") : LABEL[x.type] || x.type)}</span></li>`).join("")}</ul></div></div>`;
  return html;
}

function focusCard(it) {
  if (it.kind === "required") {
    const d = S.project.drafts[it.contract_id];
    if (it.type === "required_poc") return `<div class="focus-card"><div class="kind"><span class="pill blocking">Required</span>Point of contact · Reference ${refNo(it.contract_id)}: ${esc(d.title)}</div>
      <p>${esc(it.text)} The records on file don't give a current one, so a person has to supply it.</p>
      <input class="basis" id="poc-text" placeholder="Name, title, email, phone (e.g. Jane Roe, COR, jane.roe@agency.gov, 202-555-0100)">
      <input class="basis" id="poc-note" placeholder="How you confirmed it (who, when). Logged in the source log.">
      <div class="row"><button class="btn" data-setpoc="${esc(it.contract_id)}">Add contact</button>
      <button class="btn secondary" data-ask="${esc(it.contract_id)}">Draft a question to the PM or Contracts</button>
      <button class="btn danger" data-cflag="${esc(it.contract_id)}:none|drop_contract">Drop this reference</button></div></div>`;
    return `<div class="focus-card"><div class="kind"><span class="pill blocking">Required</span>Page limit · Reference ${refNo(it.contract_id)}: ${esc(d.title)}</div>
      <p>${esc(it.text)}</p><p class="small">Shorten it on the Draft page (click a statement you don't need, then "Cut this statement"), or check the page count in Word.</p>
      <input class="basis" id="len-note" placeholder="How you checked it fits (e.g. 'One page in Word, RFP margins and 11 pt')">
      <div class="row"><button class="btn" data-acklen="${esc(it.contract_id)}">It fits on one page</button><button class="btn secondary" data-act="godraft">Go to the draft</button></div></div>`;
  }
  if (it.kind === "cflag") {
    const d = S.project.drafts[it.id.split(":")[0]], f = d.contract_flags.find((x) => x.id === it.id);
    return `<div class="focus-card"><div class="kind"><span class="pill ${f.severity}">${f.severity === "blocking" ? "Decide" : "Acknowledge"}</span>${esc(LABEL[f.type] || f.type)} · ${esc(d.title)}</div>
      <p>${esc(f.text)}</p>${(f.evidence || []).map((ev) => quoteBtn(ev.source_doc, ev.quote, ev.quote)).join("")}
      ${f.waiting ? `<p class="small" style="color:#7A5D00"><strong>Waiting:</strong> ${esc(f.waiting.note)} (${esc(f.waiting.by)}). This still blocks export.</p>` : ""}
      <input class="basis" id="cf-note" placeholder="${f.severity === "blocking" ? "What did you do about it? (required, e.g. 'Called PM, new COR is …')" : "Optional note"}">
      <div class="row"><button class="btn" data-cflag="${f.id}|acknowledge">${f.severity === "blocking" ? "Mark handled" : "Acknowledge"}</button>
      ${f.severity === "blocking" && !f.waiting ? `<button class="btn secondary" data-cflag="${f.id}|wait">Waiting on someone</button>` : ""}
      <button class="btn danger" data-cflag="${f.id}|drop_contract">Drop this reference</button>
      <button class="btn secondary" data-ask="${esc(d.contract_id)}">Draft a question to the PM or Contracts</button></div></div>`;
  }
  const c = findClaim(it.claim_id);
  if (it.kind === "numbers") {
    const n = it.raws.length, multi = c.citations.length > 1;
    return `<div class="focus-card"><div class="kind"><span class="pill neutral">Check ${n === 1 ? "number" : n + " numbers"}</span>${esc(S.project.drafts[c.contract_id].title)}</div>
      ${contextBefore(c)}<blockquote>${markNumbers(c.text, it.raws)}</blockquote>
      <p class="small">Does the source on the right say ${n === 1 ? "this" : "each of these"}? Read the wording too: this checks the figures and ratings, not the sentence around them. ${multi ? `This statement cites ${c.citations.length} passages; use the tabs above the source.` : ""}</p>
      <div class="dwell" id="dwell" style="--dwell:${dwellFor(n) / 1000}s"><span></span></div>
      <div class="row"><button class="btn" id="confirm-num" data-confirm="${esc(c.id)}" data-n="${n}" disabled>${n === 1 ? `Confirm ${esc(it.raws[0])}` : `Confirm this statement (${n} figures)`}</button>
      <button class="btn secondary" data-editclaim="${c.id}">Something doesn't match — edit</button>
      <button class="btn secondary" data-skip>Skip for now</button></div>
      ${S.editing === c.id ? editBox(c, -1) : ""}</div>`;
  }
  const f = c.flags[it.flag_index];
  const canOverride = !["needs_input", "conflict"].includes(f.type);
  return `<div class="focus-card"><div class="kind"><span class="pill blocking">Decide</span>${esc(LABEL[f.type] || f.type)} · ${esc(S.project.drafts[c.contract_id].title)}</div>
    <blockquote>${esc(c.text)}</blockquote><p class="small">${esc(f.text)}</p>
    <div class="row"><button class="btn" data-editclaim="${c.id}">Edit statement</button>
    <button class="btn danger" data-flag="${c.id}|${it.flag_index}|remove">Remove statement</button>
    ${canOverride ? `<button class="btn secondary" data-overrideform="${c.id}|${it.flag_index}">Keep, with a reason</button>` : ""}
    ${f.type === "needs_input" || f.type === "conflict" ? `<button class="btn secondary" data-ask="${esc(c.contract_id)}">Draft a question to the PM or Contracts</button>` : ""}</div>
    ${S.editing === c.id ? editBox(c, it.flag_index) : ""}
    ${S.overriding === `${c.id}|${it.flag_index}` ? `<input class="basis" id="ov-note" placeholder="Why is it OK to keep? Logged in the source log.">
      <button class="btn" data-flag="${c.id}|${it.flag_index}|override">Keep statement</button>` : ""}</div>`;
}

function editBox(c, flagIndex) {
  return `<div style="margin-top:14px"><label class="small" for="edit-text"><strong>Corrected statement</strong></label>
    <textarea class="edit" id="edit-text">${esc(c.text.trim())}</textarea>
    <input class="basis" id="edit-note" placeholder="Basis for any new facts (e.g. 'Confirmed with PM J. Lee by phone 12/9'). Needed if the text no longer matches its source.">
    <div class="row"><button class="btn" data-saveedit="${c.id}|${flagIndex}">Save edit</button><button class="btn secondary" data-canceledit>Cancel</button></div></div>`;
}

// ----- Submit -------------------------------------------------------------
function viewSubmit() {
  const P = S.project, g = P.gate;
  const t = encodeURIComponent(S.tenant);
  const manual = [["refs", "Call each reference to confirm they're willing and reachable"], ["consent", "Written consent on file for any subcontract or partner data"],
                  ["sign", "Final read-through and sign-off by the capture lead"]];
  S.manual[P.id] = P.checklist || {};
  let html = `<h1>Submit</h1><p class="lede">Exports unlock once every number is confirmed and every flag is resolved. The source log records where each statement
    came from and who confirmed it, so an evaluator's question can be answered in minutes.</p>
    <ul class="gate">
      <li><span class="${g.numbers_pending.length ? "no" : "ok"}">${g.numbers_pending.length ? "✗" : "✓"}</span>${g.numbers_pending.length ? `${g.numbers_pending.length} key numbers still to confirm` : "All key numbers confirmed"}</li>
      <li><span class="${g.flags_open.length ? "no" : "ok"}">${g.flags_open.length ? "✗" : "✓"}</span>${g.flags_open.length ? `${g.flags_open.length} flagged statements still open` : "No open flags on statements"}</li>
      <li><span class="${g.contract_flags_open.length ? "no" : "ok"}">${g.contract_flags_open.length ? "✗" : "✓"}</span>${g.contract_flags_open.length ? `${g.contract_flags_open.length} record issues still open${g.contract_flags_open.some((f) => f.waiting) ? ` (${g.contract_flags_open.filter((f) => f.waiting).length} waiting on someone)` : ""}` : "All record issues handled"}</li>
      <li><span class="${(g.required_open || []).length ? "no" : "ok"}">${(g.required_open || []).length ? "✗" : "✓"}</span>${(g.required_open || []).length ? (g.required_open || []).map((r) => `Reference ${refNo(r.contract_id)}: ${esc(LABEL[r.type])}`).join("; ") : "Required content present (contacts, page length)"}</li></ul>`;
  if (g.ready && !g.human_checklist_done) html += `<div class="note warn">The Word file is marked <strong>DRAFT FOR INTERNAL REVIEW</strong> until the submission checklist below is complete.</div>`;
  html += g.ready ? `<div class="row"><a class="btn" href="/api/projects/${P.id}/export.docx?tenant=${t}">Download Word file${g.human_checklist_done ? "" : " (draft)"}</a>
      <a class="btn secondary" href="/api/projects/${P.id}/export.md?tenant=${t}">Markdown</a>
      <a class="btn secondary" href="/api/projects/${P.id}/source-log.csv?tenant=${t}">Source log (CSV, internal only)</a></div>`
    : `<div class="row"><button class="btn" disabled>Download Word file</button><button class="btn secondary" data-act="goreview">Finish review</button></div>`;
  html += `<h2>Before you submit (done by people)</h2><div class="panel manual">${manual.map(([k, l]) =>
    `<label><input type="checkbox" data-manual="${k}" ${S.manual[P.id][k] ? "checked" : ""}> ${esc(l)}</label>`).join("")}</div>`;
  html += `<h2>Cost of this volume</h2><div class="panel" id="cost-panel"><span class="muted small">Loading…</span></div>`;
  setTimeout(loadCost, 0);
  return html;
}

async function loadCost() {
  const el = $("#cost-panel"); if (!el) return;
  const u = await api(`/api/usage?project_id=${S.project.id}`).catch(() => null);
  if (!u) return;
  const lib = await api(`/api/usage`).catch(() => null);
  el.innerHTML = `<p style="margin:0 0 6px"><strong>$${u.cost_usd.toFixed(2)}</strong> in model usage for this volume (${u.input_tokens.toLocaleString()} input +
    ${u.output_tokens.toLocaleString()} output tokens on ${esc(u.model)}). The pitch estimates ~$0.60 per RFP.</p>
    <p class="small muted" style="margin:0">${Object.entries(u.by_task).map(([k, v]) => `${k}: ${v.calls} calls, $${v.cost_usd.toFixed(3)}`).join(" · ")}
    ${lib ? `<br>All usage this session incl. library checks: $${lib.cost_usd.toFixed(2)} (${lib.live_calls} live API calls, ${lib.calls - lib.live_calls} replayed from cache).` : ""}</p>`;
}

async function showUsage() {
  const u = await api("/api/usage");
  openModal(`<h3 style="margin-top:0">Model usage</h3><p>${esc(u.model)} · mode: ${esc(u.mode)}</p>
    <p><strong>$${u.cost_usd.toFixed(3)}</strong> total · ${u.input_tokens.toLocaleString()} input / ${u.output_tokens.toLocaleString()} output tokens · ${u.calls} calls (${u.live_calls} live)</p>
    <table class="grid"><thead><tr><th>Task</th><th class="num">Calls</th><th class="num">Tokens in</th><th class="num">Tokens out</th><th class="num">Cost</th></tr></thead><tbody>
    ${Object.entries(u.by_task).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v.calls}</td><td class="num">${v.input_tokens.toLocaleString()}</td><td class="num">${v.output_tokens.toLocaleString()}</td><td class="num">$${v.cost_usd.toFixed(3)}</td></tr>`).join("")}
    </tbody></table><div class="row" style="margin-top:14px"><button class="btn secondary" data-close>Close</button></div>`);
}

function openModal(html) { $("#modal-body").innerHTML = html; $("#modal").showModal(); $("#modal [data-close]")?.addEventListener("click", () => $("#modal").close()); }

// ---------------------------------------------------------------- source rail
function clearSource() { $("#source").innerHTML = `<div class="src-empty"><p class="src-hint">Sources open here.</p><p>Click any underlined statement, flag or piece of evidence to see the exact passage it comes from.</p></div>`; }

function tidy(html) {
  // Light Markdown cleanup for reading; indices were already applied, so this only changes display.
  return html.replace(/\*\*/g, "").replace(/^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-*:?\s*$/gm, "").replace(/\|/g, '<span class="pipe">│</span>');
}
function withNums(html, nums) {
  if (!nums || !nums.length) return html;
  const pats = [...nums].sort((a, b) => b.length - a.length).map((r) => esc(r).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return html.replace(/(<mark id="hl">)([\s\S]*?)(<\/mark>)/, (_, a, body, c) => a + body.replace(new RegExp(`(${pats.join("|")})`, "g"), '<b class="numhit">$1</b>') + c);
}
function highlight(text, hl, start, end) {
  if (start != null && end != null && end > start && end <= text.length && (!hl || text.slice(start, end).trim() === hl.trim())) {
    return esc(text.slice(0, start)) + `<mark id="hl">${esc(text.slice(start, end))}</mark>` + esc(text.slice(end));
  }
  if (hl) {
    const norm = (s) => s.replace(/\s+/g, " ").toLowerCase();
    // Map normalized index back to original by scanning.
    const n = norm(hl.replace(/\*\*/g, "").replace(/\|/g, " ")).trim().slice(0, 160);
    const map = []; let flat = "";
    for (let i = 0; i < text.length; i++) {
      const ch = text[i] === "|" || text[i] === "*" ? " " : text[i];
      if (/\s/.test(ch)) { if (flat.endsWith(" ")) continue; flat += " "; } else flat += ch.toLowerCase();
      map.push(i); while (map.length < flat.length) map.push(i);
    }
    const at = flat.indexOf(n);
    if (at >= 0 && n.length > 3) {
      const s = map[at], e = (map[Math.min(at + n.length - 1, map.length - 1)] || s) + 1;
      return esc(text.slice(0, s)) + `<mark id="hl">${esc(text.slice(s, e))}</mark>` + esc(text.slice(e));
    }
  }
  return esc(text);
}

async function showSource(docId, opts = {}) {
  const [cid, file] = String(docId || "").split("/");
  const rail = $("#source"); rail.classList.add("open");
  if (!file) { rail.innerHTML = `<div class="src-missing">The source document for this passage couldn't be identified.</div>`; return; }
  try {
    const d = await api(`/api/docs/${encodeURIComponent(cid)}/${encodeURIComponent(file)}`);
    const rec = S.library.records.find((r) => r.contract_id === cid);
    const tabs = (opts.tabs || []).length > 1 ? `<div class="src-tabs">${opts.tabs.map((t, i) => `<button class="${i === opts.tabIndex ? "on" : ""}" data-tab="${i}">Source ${i + 1}</button>`).join("")}</div>` : "";
    rail.innerHTML = `<div class="src-head"><div class="kind">${esc({ contract: "Contract record", cpars: "CPARS evaluation", status_report: "Status report", prior_proposal: "Old proposal write-up (marketing text)", notes: "Internal note" }[d.kind] || "Document")}</div>
      <h3>${esc(docId)}</h3>${rec?.title ? `<div class="small muted">${esc(rec.title)}</div>` : ""}${tabs}</div>
      ${opts.warn ? `<div class="src-missing">${esc(opts.warn)}</div>` : ""}
      <div class="src-body">${tidy(withNums(highlight(d.text, opts.hl, opts.start, opts.end), opts.nums))}</div>`;
    rail.querySelectorAll("[data-tab]").forEach((b) => b.onclick = () => opts.onTab(+b.dataset.tab));
    const m = $("#hl"); if (m) m.scrollIntoView({ block: "center" });
    if (opts.hl && !m) rail.querySelector(".src-body").insertAdjacentHTML("beforebegin", `<div class="src-missing">The quoted text wasn't found in this document.</div>`);
  } catch (e) { rail.innerHTML = `<div class="src-missing">${esc(e.message)}</div>`; }
}

async function showRfp(hl) {
  const rail = $("#source"); rail.classList.add("open");
  const text = await api(`/api/projects/${S.project.id}/rfp`);
  rail.innerHTML = `<div class="src-head"><div class="kind">RFP</div><h3>${esc(S.project.rfp_id)}</h3></div><div class="src-body">${highlight(text, hl)}</div>`;
  const m = $("#hl"); if (m) m.scrollIntoView({ block: "center" });
}

function showClaimSource(c, idx = 0, onShown) {
  S.selectedClaim = c.id;
  document.querySelectorAll(".claim.focus").forEach((x) => x.classList.remove("focus"));
  document.querySelector(`[data-claim="${CSS.escape(c.id)}"]`)?.classList.add("focus");
  if (!c.citations.length) {
    $("#source").classList.add("open");
    $("#source").innerHTML = `<div class="src-head"><div class="kind">No source</div><h3>This statement doesn't cite any document</h3></div>
      <p>The agent wrote it without pointing to a source. It can't be exported until someone edits it to match a source, explains its basis, or removes it.</p>`;
    cutButton(c); onShown && onShown(); return;
  }
  const ct = c.citations[idx];
  showSource(ct.doc_id, { hl: ct.cited_text, start: ct.start, end: ct.end, tabs: c.citations, tabIndex: idx,
    nums: (c.numbers || []).map((n) => n.raw.replace(/^\$/, "").replace(/\s?(million|M|%|percent)$/i, "")).filter((x) => x.length > 1),
    onTab: (i) => showClaimSource(c, i, onShown) }).then(() => { cutButton(c); onShown && onShown(); });
}

// On the Draft page a selected statement can be cut, e.g. to bring a reference back to one page. One at a time, logged.
function cutButton(c) {
  if (S.view !== "draft" || c.removed || c.structure) return;
  $("#source").querySelector(".src-head")?.insertAdjacentHTML("beforeend",
    `<div class="row" style="margin-top:8px"><button class="btn secondary" id="cut-claim" style="padding:5px 12px">Cut this statement</button>
     <span class="small muted">Removes it from the reference. Logged in the source log.</span></div>`);
  const b = $("#cut-claim"); if (!b) return;
  b.onclick = () => { if (!confirm("Cut this statement from the reference?")) return;
    run("cut", async () => { await reviewPost({ kind: "remove_claim", claim_id: c.id }); clearSource(); toast("Statement cut."); }); };
}

// ---------------------------------------------------------------- events
function bind() {
  const main = $("#main");
  main.querySelectorAll("[data-act]").forEach((b) => b.onclick = () => ACT[b.dataset.act.split(":")[0]]?.(b.dataset.act));
  document.querySelectorAll("[data-doc]").forEach((b) => b.onclick = (e) => { e.stopPropagation(); showSource(b.dataset.doc, { hl: b.dataset.hl }); });
  main.querySelectorAll("[data-rfp]").forEach((b) => b.onclick = () => showRfp(b.dataset.rfp));
  main.querySelectorAll("[data-lib]").forEach((tr) => tr.onclick = () => { S.libOpen = S.libOpen === tr.dataset.lib ? null : tr.dataset.lib; render(); });
  main.querySelectorAll("[data-match]").forEach((tr) => tr.onclick = (e) => { if (e.target.closest("input")) return; S.matchOpen = S.matchOpen === tr.dataset.match ? null : tr.dataset.match; render(); });
  main.querySelectorAll("[data-pick]").forEach((cb) => cb.onchange = () => run("pick", async () => {
    let sel = S.project.selection.filter((x) => x !== cb.dataset.pick);
    if (cb.checked) sel.push(cb.dataset.pick);
    const order = S.project.ranking.rows.map((r) => r.contract_id);
    sel.sort((a, b) => order.indexOf(a) - order.indexOf(b));
    S.project = await api(`/api/projects/${S.project.id}/selection`, { method: "PUT", body: { selection: sel } });
  }));
  main.querySelectorAll("[data-claim]").forEach((el) => {
    const open = () => showClaimSource(findClaim(el.dataset.claim));
    el.onclick = open; el.onkeydown = (e) => { if (e.key === "Enter") open(); };
  });
  main.querySelectorAll("[data-resolve-issue]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    const [cid, idx] = b.dataset.resolveIssue.split("|");
    openModal(`<h3 style="margin-top:0">Mark resolved</h3><p class="small">Say what was done. This note stays on the record.</p>
      <input class="basis" id="ri-note" placeholder="e.g. PM confirmed 99.95% is correct; old proposal was wrong"><div class="row">
      <button class="btn" id="ri-save">Save</button><button class="btn secondary" data-close>Cancel</button></div>`);
    $("#ri-save").onclick = () => run("ri", async () => {
      const note = $("#ri-note").value.trim(); if (note.length < 5) throw new Error("Add a short note.");
      await api(`/api/library/${cid}/issues/${idx}/resolve`, { method: "POST", body: { note } });
      $("#modal").close(); S.library = await api("/api/library");
    });
  });
  // review
  main.querySelectorAll("[data-qi]").forEach((li) => li.onclick = () => { S.reviewIdx = +li.dataset.qi; S.editing = S.overriding = null; render(); });
  main.querySelector("[data-skip]")?.addEventListener("click", () => { S.reviewIdx++; S.editing = null; render(); });
  main.querySelectorAll("[data-editclaim]").forEach((b) => b.onclick = () => { S.editing = b.dataset.editclaim; S.overriding = null; render(); });
  main.querySelector("[data-canceledit]")?.addEventListener("click", () => { S.editing = null; render(); });
  main.querySelectorAll("[data-overrideform]").forEach((b) => b.onclick = () => { S.overriding = b.dataset.overrideform; S.editing = null; render(); });
  main.querySelectorAll("[data-saveedit]").forEach((b) => b.onclick = () => run("edit", async () => {
    const [cid, fi] = b.dataset.saveedit.split("|");
    try {
      await reviewPost({ kind: "edit_claim", claim_id: cid, flag_index: +fi, new_text: $("#edit-text").value, note: $("#edit-note").value });
    } catch (e) { S.project = await api(`/api/projects/${S.project.id}`); throw e; }
    S.editing = null; toast("Edit saved and re-checked against the sources.");
  }));
  main.querySelectorAll("[data-flag]").forEach((b) => b.onclick = () => run("flag", async () => {
    const [cid, fi, action] = b.dataset.flag.split("|");
    await reviewPost({ kind: "resolve_flag", claim_id: cid, flag_index: +fi, action, note: $("#ov-note")?.value || "" });
    S.overriding = null; toast(action === "remove" ? "Statement removed." : "Kept, with your reason logged.");
  }));
  main.querySelectorAll("[data-cflag]").forEach((b) => b.onclick = () => run("cflag", async () => {
    const [fid, action] = b.dataset.cflag.split("|");
    if (action === "drop_contract" && !confirm("Drop this reference from the volume? You can pick a replacement on Search & score.")) return;
    await reviewPost({ kind: "resolve_contract_flag", flag_id: fid, action, note: $("#cf-note")?.value || "" });
    toast(action === "drop_contract" ? "Reference dropped." : action === "wait" ? "Marked as waiting. It still blocks export." : "Done.");
  }));
  const conf = $("#confirm-num");
  if (conf) {
    const claimId = conf.dataset.confirm, key = claimId, need = dwellFor(+conf.dataset.n || 1);
    const startDwell = () => {
      S.dwellStart = performance.now(); S.dwellKey = key;
      const bar = $("#dwell"); bar.classList.remove("run"); void bar.offsetWidth; bar.classList.add("run");
      setTimeout(() => { if (S.dwellKey === key && $("#confirm-num")) $("#confirm-num").disabled = false; }, need);
    };
    if (S.dwellKey !== key) showClaimSource(findClaim(claimId), 0, startDwell);
    else { const el = performance.now() - S.dwellStart; if (el >= need) conf.disabled = false; else setTimeout(() => { if ($("#confirm-num")) $("#confirm-num").disabled = false; }, need - el); $("#dwell").classList.add("run"); }
    conf.onclick = () => run("confirm", async () => {
      await reviewPost({ kind: "confirm_statement", claim_id: claimId, dwell_ms: Math.round(performance.now() - S.dwellStart) });
      S.dwellKey = null;
    });
  } else {
    const it = S.view === "review" ? queue()[S.reviewIdx] : null;
    if (it && it.kind === "flag") { const c = findClaim(it.claim_id); if (S.selectedClaim !== c.id) showClaimSource(c); }
    if (it && it.kind === "cflag") { const d = S.project.drafts[it.id.split(":")[0]]; const f = d.contract_flags.find((x) => x.id === it.id); const ev = (f.evidence || [])[0]; if (ev && S.lastCflag !== it.id) { S.lastCflag = it.id; showSource(ev.source_doc, { hl: ev.quote }); } }
  }
  main.querySelectorAll("[data-setpoc]").forEach((b) => b.onclick = () => run("poc", async () => {
    await reviewPost({ kind: "set_contact", contract_id: b.dataset.setpoc, contact: $("#poc-text").value, note: $("#poc-note").value });
    toast("Contact added. It's marked as supplied by you in the source log.");
  }));
  main.querySelectorAll("[data-acklen]").forEach((b) => b.onclick = () => run("len", async () => {
    await reviewPost({ kind: "ack_length", contract_id: b.dataset.acklen, note: $("#len-note").value });
  }));
  main.querySelector("[data-showcarried]")?.addEventListener("click", () => { S.showCarried = !S.showCarried; render(); });
  main.querySelectorAll("[data-recheck]").forEach((b) => b.onclick = () => run("recheck", async () => {
    await reviewPost({ kind: "recheck_carried", claim_id: b.dataset.recheck });
    toast("Sent back for a fresh check. It's in the queue now.");
  }));
  main.querySelectorAll("[data-view-mode]").forEach((b) => b.onclick = () => { S.tableView = b.dataset.viewMode === "table"; render(); });
  if (S.view === "review" && S.tableView) {
    S.rowSeen = S.rowSeen || {};
    const obs = new IntersectionObserver((ents) => ents.forEach((e) => {
      const id = e.target.dataset.row, need = dwellFor(+e.target.dataset.n || 1);
      if (e.isIntersecting && !S.rowSeen[id]) {
        S.rowSeen[id] = performance.now();
        setTimeout(() => { const b = main.querySelector(`[data-rowconfirm="${CSS.escape(id)}"]`); if (b) b.disabled = false; }, need);
      }
    }), { threshold: 0.6 });
    main.querySelectorAll("tr[data-row]").forEach((tr) => {
      const id = tr.dataset.row, need = dwellFor(+tr.dataset.n || 1);
      if (S.rowSeen[id] && performance.now() - S.rowSeen[id] >= need) tr.querySelector("[data-rowconfirm]").disabled = false;
      else obs.observe(tr);
    });
    main.querySelectorAll("[data-rowconfirm]").forEach((b) => b.onclick = () => run("rowconfirm", async () => {
      const id = b.dataset.rowconfirm, y = main.scrollTop;
      await reviewPost({ kind: "confirm_statement", claim_id: id, dwell_ms: Math.round(performance.now() - S.rowSeen[id]) });
      requestAnimationFrame(() => { main.scrollTop = y; });
    }));
    main.querySelectorAll("[data-editclaim-table]").forEach((b) => b.onclick = () => {
      S.tableView = false; const q = queue(); S.reviewIdx = Math.max(0, q.findIndex((x) => x.claim_id === b.dataset.editclaimTable)); S.editing = b.dataset.editclaimTable; render();
    });
  }
  main.querySelectorAll("[data-ask]").forEach((b) => b.onclick = () => run("ask", async () => {
    const r = await api(`/api/library/${b.dataset.ask}/followup?project_id=${S.project.id}`, { method: "POST" });
    openModal(`<h3 style="margin-top:0">Question for the program manager or Contracts</h3><p class="small muted">Send it yourself. When the answer comes back, record it on the card with who answered and when.</p>
      <pre>${esc(r.email)}</pre><div class="row"><button class="btn" id="copy-email">Copy</button><button class="btn secondary" data-close>Close</button></div>`);
    $("#copy-email").onclick = () => navigator.clipboard.writeText(r.email).then(() => toast("Copied."));
  }));
  main.querySelectorAll("[data-manual]").forEach((cb) => cb.onchange = () => {
    // Read the ticks before run() re-renders the page, or the new tick is lost and nothing is saved.
    const v = {}; main.querySelectorAll("[data-manual]").forEach((x) => { v[x.dataset.manual] = x.checked; });
    S.project.checklist = v;
    run("checklist", async () => { S.project = await api(`/api/projects/${S.project.id}/checklist`, { method: "PUT", body: v }); });
  });
}

async function reviewPost(body) {
  S.project = await api(`/api/projects/${S.project.id}/review`, { method: "POST", body });
}

const ACT = {
  scan: () => run("scan", async () => { await api("/api/library/scan", { method: "POST" }); S.library = await api("/api/library"); toast("Library checked."); }),
  rescan: () => run("rescan", async () => { await api("/api/library/scan?force=true", { method: "POST" }); S.library = await api("/api/library"); toast("Library re-checked."); }),
  newproj: () => run("newproj", async () => {
    const p = await api("/api/projects", { method: "POST", body: { rfp_id: $("#rfp-pick").value } });
    await loadTenant(); await openProject(p.id); go("intake");
  }),
  search: () => run("search", async () => { S.q = $("#q").value; S.hits = (await api(`/api/search?q=${encodeURIComponent(S.q)}`)).hits; }),
  followup: (key) => run(key, async () => {
    const cid = key.split(":")[1];
    // With a volume open, the follow-up knows the RFP (same-agency warning, coverage-gap questions).
    const r = await api(`/api/library/${cid}/followup${S.project?.requirements ? `?project_id=${S.project.id}` : ""}`, { method: "POST" });
    openModal(`<h3 style="margin-top:0">Draft follow-up</h3><p class="small muted">Review and send it from your own email. The agent doesn't send messages.</p>
      <pre>${esc(r.email)}</pre><div class="row"><button class="btn" id="copy-email">Copy</button><button class="btn secondary" data-close>Close</button></div>`);
    $("#copy-email").onclick = () => navigator.clipboard.writeText(r.email).then(() => toast("Copied."));
  }),
  intake: () => run("intake", async () => { S.project = await api(`/api/projects/${S.project.id}/intake`, { method: "POST" }); }),
  confirmreq: () => run("confirmreq", async () => {
    const r = S.project.requirements;
    const areas = r.scope_areas.map((a, i) => ({ ...a, label: $(`[data-area="${i}"]`)?.value || a.label }));
    S.project = await api(`/api/projects/${S.project.id}/requirements`, { method: "PUT", body: {
      confirm: true, max_references: +$("#f-max").value, recency_cutoff: $("#f-cut").value,
      min_total_value_usd: +$("#f-tot").value, min_annual_value_usd: +$("#f-ann").value, size_rule: $("#f-rule").value, scope_areas: areas } });
    go("match");
  }),
  gomatch: () => go("match"),
  match: () => run("match", async () => {
    if (S.library.records.some((r) => r.health === "not_scanned")) { toast("Checking the library first…"); await api("/api/library/scan", { method: "POST" }); S.library = await api("/api/library"); }
    S.project = await api(`/api/projects/${S.project.id}/match`, { method: "POST" });
  }),
  draft: () => run("draft", async () => { S.project = await api(`/api/projects/${S.project.id}/draft`, { method: "POST" }); go("draft"); }),
  redraft: () => { if (confirm("Redraft? Review decisions on the current draft will be lost.")) run("redraft", async () => { S.project = await api(`/api/projects/${S.project.id}/draft`, { method: "POST" }); S.reviewIdx = 0; S.selectedClaim = S.editing = S.overriding = S.dwellKey = null; }); },
  goreview: () => { S.reviewIdx = 0; go("review"); },
  gosubmit: () => go("submit"),
  godraft: () => go("draft"),
};

boot().catch((e) => { $("#main").innerHTML = `<div class="empty"><p><strong>Couldn't start.</strong> ${esc(e.message)}</p></div>`; });
