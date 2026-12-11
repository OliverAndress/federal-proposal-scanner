"""Draft one reference narrative per selected contract, with a source on every claim.

Uses the Claude API citations feature: each contract document is sent as a `document` block with
citations enabled, and the model's answer comes back as text blocks that carry the exact passages
they rely on. Code then:
  - marks any substantive block with no citation as UNSOURCED
  - checks every key number in a block appears in the text it cites (else NUMBER NOT IN SOURCE)
  - marks blocks that cite only prior proposal write-ups as SELF-REPORTED ONLY
  - turns [CONFLICT: ...] / [NEEDS INPUT: ...] placeholders into flags a person must resolve
  - carries the contract's unresolved record issues (stale contact, partner data...) into the review.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

from . import llm, projects
from .grounding import key_numbers, number_supported
from .records import cached_records
from .store import TenantStore

SYSTEM = """[TASK:draft]
You write the past performance reference narrative for ONE contract in a federal proposal.
Use ONLY the attached documents. Cite them for every factual statement.

Format (Markdown, at most 320 words in total so it fits on one page with its headings; shorter is better):
### <Short title of the work>
**Contract number:** ... **Customer:** ... **Contract type:** ... **Role:** ... **Total value:** ...
**Period of performance:** ... **Point of contact:** name, title, email, phone
#### Relevance to this requirement
One short paragraph per RFP scope area that this contract genuinely supports, starting with its label
in bold, e.g. **(a) Enterprise IT service desk.** Skip areas it doesn't support; never stretch.
#### Performance quality
CPARS ratings exactly as written, including any Marginal or Unsatisfactory rating. Do not soften.
#### Key results
2-4 sentences with specific, sourced results.

Hard rules:
- Never invent or round a number. Copy figures as they appear in the source.
- If two documents disagree on a figure, do not choose. Write [CONFLICT: <metric> is X in <doc> and Y in <doc>].
- If required information is missing or known to be out of date (e.g. a contact who has left),
  write [NEEDS INPUT: <what is needed>] instead of using it.
- Prefer primary records (contract, CPARS, status reports). If a claim appears ONLY in a prior proposal
  write-up, either omit it or write [SELF-REPORTED: <claim>].
- If notes say partner/prime information lacks consent for disclosure, do not use that information;
  write [NEEDS INPUT: written consent from <partner>] where it would go.
- No marketing filler. Write dates as "June 20, 2025", not "06-20".
- Be balanced and complete: when you cite a weakness, include any fix or corrective action the same source
  states (e.g. "...; the contractor has since added those checks"). Include strengths on file, not only
  negatives. Report every CPARS rating, but you don't need to narrate every criticism.
- No tables. Write CPARS ratings in a sentence (e.g. "Quality: Very Good; Schedule: Marginal") so each can be cited.
- Report ratings as they appear; don't add summary sentences the documents don't state (e.g. "There were
  no Marginal ratings"). Keep every sentence traceable to a document.

Notes for the reviewer (gaps, scope areas you left out and why, figures you chose not to use) do NOT go in
the narrative. If you have any, put them at the very end, after a line containing only ---NOTES---,
as short bullets. Everything after that line is shown to the reviewer and never exported."""

# The closing bracket is optional: with citations on, a placeholder is often split across text blocks
# ("[CONFLICT: availability is " + cited "99.95%" + ...), and the opening half must still count.
_PLACEHOLDER = re.compile(r"\[\s*(CONFLICT|NEEDS?[ _-]?INPUT|SELF[ _-]?REPORTED)\b[^\]]*\]?", re.IGNORECASE)
_STRUCTURE = re.compile(r"^[\s#*_:\-\.\(\),;|]*$")


def _placeholder_type(kind: str) -> str:
    k = re.sub(r"[^A-Z]", "", kind.upper())
    return "conflict" if k == "CONFLICT" else "self_reported" if k.startswith("SELF") else "needs_input"


def _line_is_structure(t: str) -> bool:
    t = t.strip()
    if not t or _STRUCTURE.match(t):
        return True
    if t.startswith("#"):
        return True
    stripped = re.sub(r"[*#_]", "", t).strip()
    # Labels like "**Contract number:**" or "(a) Enterprise IT service desk." are structure, not claims.
    # A label never carries a figure ("Total value: $18.4M Period:" is a claim).
    if stripped.endswith(":") and len(stripped.split()) <= 5 and not re.search(r"\d", stripped):
        return True
    if re.match(r"^\([a-z]\)\s[^.]{0,60}\.?$", stripped) and len(stripped.split()) <= 8:
        return True
    # Connectives between cited spans ("and", "through"). Capitalised fragments ("Very Good", a name)
    # are facts and need a source.
    return len(stripped.split()) <= 2 and not re.search(r"[\dA-Z]", stripped)


def _is_structure(text: str) -> bool:
    """True only if EVERY line is a heading, label or connective. An uncited block often starts with a
    heading and carries a sentence after it; that sentence must not ride through as 'structure'."""
    return all(_line_is_structure(line) for line in text.splitlines())


_NOTES_MARK = re.compile(r"-{3}\s*NOTES\s*-{3}|\n\s*-{3,}\s*\n+\s*\**\s*(?:reviewer notes|notes for (?:the )?reviewer)", re.I)


def split_notes(resp: dict) -> tuple[list[dict], str]:
    """Separate the narrative from the agent's notes to the reviewer (after ---NOTES---)."""
    blocks, notes = [], []
    in_notes = False
    for b in resp.get("content") or []:
        if b.get("type") != "text":
            continue
        if in_notes:
            notes.append(b.get("text") or "")
            continue
        m = _NOTES_MARK.search(b.get("text") or "")
        if m:
            in_notes = True
            before, after = b["text"][:m.start()], b["text"][m.end():]
            if before.strip():
                blocks.append({**b, "text": before})
            notes.append(after)
        else:
            blocks.append(b)
    note_text = re.sub(r"\n{3,}", "\n\n", "".join(notes)).strip()
    return blocks, note_text


_FIX = re.compile(r"\b(has since|have since|since (?:added|implemented|corrected|resolved|fixed|improved)|corrective action|"
                  r"(?:was|were|has been|have been) (?:corrected|resolved|remediated|fixed)|remediat\w*|"
                  r"no recurrence|did not recur|has not recurred)\b", re.I)
_FIX_WORDS = re.compile(r"since|correct|resolv|remediat|fix|recur|improv|recover|added|implement", re.I)


def _continuation(doc_text: str, end) -> str:
    """The rest of the source sentence after a cited span (the API may cite part of a sentence)."""
    if not isinstance(end, int) or not doc_text or end >= len(doc_text):
        return ""
    tail = doc_text[end:end + 260]
    m = re.search(r"(?<=[.!?])\s|\n\s*\n", tail)
    return tail[:m.start()] if m else tail


_LABEL = re.compile(r"^(\s*(?:[-*]\s+)?\*\*[^*\n]{1,60}?:\*\*\s*)(\S.*)$", re.S)
_TRAILING_LABEL = re.compile(r"^(.*[^\s*])(\s+\*\*[^*\n]{1,60}?:\*\*\s*)$", re.S)


def _split_uncited(text: str) -> list[str]:
    """Break an uncited block into lines, and peel a leading bold label ("**Point of contact:** ") off its
    value, so headings and labels become structure and only the real content is reviewed or removed."""
    out = []
    for part in re.split(r"(\n+)", text):
        if not part:
            continue
        m = _LABEL.match(part) if not part.startswith("\n") else None
        if m:
            out += [m.group(1), m.group(2)]
            continue
        # "[NEEDS INPUT: address] **Contract type:** ": the next field's label trails the content. Peel it off,
        # or removing the placeholder would take the label with it ("...Kansas City, MOHybrid, ...").
        t = _TRAILING_LABEL.match(part) if not part.startswith("\n") else None
        out += [t.group(1), t.group(2)] if t and _PLACEHOLDER.search(t.group(1)) else [part]
    return out


def _claims_from(resp: dict, docs_by_index: list[dict], cid: str, doc_texts: list[str] | None = None) -> list[dict]:
    claims = []
    blocks = resp.get("content") or []
    # Drop chat preamble ("Here is the narrative:") so it can't end up in the exported volume: any
    # uncited text before the first Markdown heading is not part of the reference.
    first = next((i for i, b in enumerate(blocks) if b.get("type") == "text"
                  and re.search(r"^\s*#", b.get("text") or "", re.M)), None)
    for i, block in enumerate(blocks):
        if block.get("type") != "text":
            continue
        text = block.get("text") or ""
        if first is not None and not block.get("citations"):
            if i < first:
                continue
            if i == first:
                text = text[re.search(r"^\s*#", text, re.M).start():].lstrip()
        if not text:
            continue
        pieces = [text] if block.get("citations") else _split_uncited(text)
        for k, piece in enumerate(pieces):
            _add_claim(claims, block, piece, f"{cid}:{i}" if len(pieces) == 1 else f"{cid}:{i}.{k}",
                       docs_by_index, cid, doc_texts)
    claims = _merge_split_placeholders(claims)
    _absorb_lead_ins(claims)
    _drop_fixes_stated_elsewhere(claims)
    return claims


def _drop_fixes_stated_elsewhere(claims: list[dict]) -> None:
    """A fix found only in the sentence AFTER the cited one isn't left out if another statement in this
    reference cites that sentence and says it. (A fix inside the cited passage itself always counts.)"""
    stated = " ".join(ct["cited_text"] for c in claims if not c["structure"] and _FIX_WORDS.search(c["text"])
                      for ct in c["citations"])
    for c in claims:
        c["flags"] = [f for f in c["flags"] if not (f["type"] == "left_out_context" and f.get("fix_after")
                                                    and f["fix_after"] in stated)]


_OPEN_PLACEHOLDER = re.compile(r"\[\s*(?:CONFLICT|NEEDS?[ _-]?INPUT|SELF[ _-]?REPORTED)\b[^\]]*$", re.IGNORECASE)


def _merge_split_placeholders(claims: list[dict]) -> list[dict]:
    """With citations on, one placeholder can arrive in pieces ("[NEEDS INPUT: ... The COR on file, " +
    cited "retired in July 2025" + ".]"). Fold the pieces into a single placeholder statement, so Remove,
    Edit or a supplied contact takes the whole bracket and no tail ("...was ever designated.]") is left."""
    out, i = [], 0
    while i < len(claims):
        c = claims[i]
        out.append(c)
        i += 1
        if c["structure"] or not _OPEN_PLACEHOLDER.search(c["text"]):
            continue
        j = i
        while j < len(claims) and j < i + 8 and "]" not in claims[j]["text"] and "\n" not in claims[j]["text"]:
            j += 1
        if j >= len(claims) or j >= i + 8 or "]" not in claims[j]["text"]:
            continue  # never closed in this paragraph: leave the opening half flagged as it is
        last = claims[j]
        head, rest = last["text"][:last["text"].index("]") + 1], last["text"][last["text"].index("]") + 1:]
        if "\n" in head:
            continue
        c["text"] += "".join(x["text"] for x in claims[i:j]) + head
        c["citations"] = c["citations"] + [ct for x in claims[i:j + 1] for ct in x["citations"]]
        _check_claim(c)
        c["flags"] = [f for f in c["flags"] if f["text"].startswith("[")]  # it's a placeholder, not a statement
        if rest:
            last["text"] = rest
            if not last["structure"]:
                _check_claim(last)
            out.append(last)
        i = j + 1
    return out


def _add_claim(claims, block, text, claim_id, docs_by_index, cid, doc_texts):
    """Build one reviewable statement (or a structure piece) from a block or a piece of one."""
    cites = []
    for c in block.get("citations") or []:
        di = c.get("document_index")
        meta = docs_by_index[di] if isinstance(di, int) and 0 <= di < len(docs_by_index) else {}
        cont = _continuation(doc_texts[di], c.get("end_char_index")) if doc_texts and isinstance(di, int) and 0 <= di < len(doc_texts) else ""
        cites.append({"doc_id": meta.get("doc_id") or c.get("document_title") or "", "kind": meta.get("kind"),
                      "cited_text": c.get("cited_text") or "", "continues": cont,
                      "start": c.get("start_char_index"), "end": c.get("end_char_index")})
    claim = {"id": claim_id, "contract_id": cid, "text": text, "citations": cites,
             "structure": False, "flags": [], "numbers": [], "status": "open", "removed": False}
    placeholders = _PLACEHOLDER.findall(text)
    if not cites and _is_structure(text) and not placeholders:
        claim["structure"] = True
        claim["status"] = "n/a"
        claims.append(claim)
        return
    _check_claim(claim)
    claims.append(claim)


_MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
_DATE_WORDS = re.compile(rf"\b{_MONTHS}(?:\s+\d{{1,2}},?)?\s+\d{{4}}\b|\b(?:19|20)\d{{2}}\b")


def _is_lead_in(text: str) -> bool:
    """A short uncited phrase that only introduces the cited fact right after it ('Operations include ',
    'Interim CPARS, assessment period '). No digits, at most 6 words, no sentence end."""
    for line in text.splitlines():
        if _line_is_structure(line):
            continue
        line = re.sub(r"^\s*(?:[-*]\s+)?\*\*[^*\n]{1,80}\*\*\s*", "", line)  # leading bold label "(c) ITIL…"
        line = re.sub(_DATE_WORDS, "", line)  # "In October 2026," carries no fact of its own
        t = re.sub(r"[*_#]", "", line).strip().lstrip(".,;:- ").strip()
        if not t:
            continue
        if re.search(r"\d", t) or len(t.split()) > 6 or re.search(r"[.!?]$", t):
            return False
    return True


def _absorb_lead_ins(claims: list[dict]) -> None:
    for i, c in enumerate(claims):
        if c["structure"] or c["citations"] or [f["type"] for f in c["flags"]] != ["unsourced"]:
            continue
        nxt = next((x for x in claims[i + 1:] if not x["structure"]), None)
        if nxt and nxt["citations"] and _is_lead_in(c["text"]):
            c["structure"], c["status"], c["flags"], c["numbers"], c["lead_in"] = True, "n/a", [], [], True


def _check_claim(claim: dict) -> None:
    """(Re)compute numbers and flags for one claim from its current text and citations."""
    text, cites = claim["text"], claim["citations"]
    cited_text = " ".join(c["cited_text"] for c in cites)
    old_confirmed = {n["raw"]: n.get("confirmed") for n in claim.get("numbers", [])}
    nums, seen = [], set()
    for n in key_numbers(_PLACEHOLDER.sub("", text)):
        if n["raw"] in seen:  # the same figure twice in one statement is one thing to confirm
            continue
        seen.add(n["raw"])
        supported = bool(cites) and number_supported(n, cited_text)
        nums.append({"raw": n["raw"], "value": n["value"], "supported": supported,
                     "confirmed": old_confirmed.get(n["raw"]) if supported else None})
    # CPARS adjectival ratings are what evaluators compare first: check them like numbers.
    if any(c.get("kind") == "cpars" for c in cites):
        for r in dict.fromkeys(re.findall(r"\b(Exceptional|Very Good|Satisfactory|Marginal|Unsatisfactory)\b", _PLACEHOLDER.sub("", text))):
            if r in seen:
                continue
            seen.add(r)
            sup = bool(re.search(rf"\b{r}\b", cited_text))
            nums.append({"raw": r, "value": None, "kind": "rating", "supported": sup,
                         "confirmed": old_confirmed.get(r) if sup else None})
    claim["numbers"] = nums

    keep = [f for f in claim.get("flags", []) if f.get("resolved")]
    flags = []
    for m in _PLACEHOLDER.finditer(text):
        ftype = _placeholder_type(m.group(1))
        flags.append({"type": ftype, "severity": "blocking", "text": m.group(0)})
    if not cites and not _is_structure(text) and not flags:
        flags.append({"type": "unsourced", "severity": "blocking",
                      "text": "This statement has no source. Add one, rewrite it, or remove it."})
    for n in nums:
        if not n["supported"] and cites:
            flags.append({"type": "number_not_in_source", "severity": "blocking",
                          "text": f"{n['raw']} does not appear in the cited source text."})
    # Selective quoting: the source states a fix or corrective action that the statement leaves out.
    for c in cites:
        ctx = (c.get("cited_text") or "") + " " + (c.get("continues") or "")
        m = _FIX.search(ctx)
        if m and not _FIX_WORDS.search(text):
            snippet = ctx[max(0, m.start() - 60):m.end() + 60].strip()
            flags.append({"type": "left_out_context", "severity": "blocking",
                          "text": f"The source goes on to say: \u201c\u2026{snippet}\u2026\u201d. The statement leaves that out."})
            after = m.start() - len(c.get("cited_text") or "") - 1
            if after >= 0:  # the fix is in the following text, not in the cited passage
                flags[-1]["fix_after"] = (c.get("continues") or "")[max(0, after - 30):after + len(m.group(0))]
            break
    if cites and all(c.get("kind") == "prior_proposal" for c in cites):
        flags.append({"type": "self_reported", "severity": "blocking",
                      "text": "Only supported by an old proposal write-up (marketing text), not a primary record."})
    # Preserve resolutions for flags that still apply.
    resolved_keys = {(f["type"], f["text"]): f for f in keep}
    final = []
    for f in flags:
        prev = resolved_keys.get((f["type"], f["text"]))
        final.append(prev if prev else f)
    claim["flags"] = final


def draft_contract(store: TenantStore, proj: dict, cid: str, record: dict) -> dict:
    req = proj["requirements"]
    c = store.contract(cid)
    docs_meta, content, doc_texts = [], [], []
    for d in c.docs:
        if not d.text.strip():  # the API rejects empty documents; skipping keeps document_index aligned
            continue
        docs_meta.append({"doc_id": d.doc_id, "kind": d.kind})
        doc_texts.append(d.text)
        content.append({"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": d.text},
                        "title": d.doc_id, "context": f"Document type: {d.kind}", "citations": {"enabled": True}})
    areas = "\n".join(f"({a.get('id')}) {a.get('label')}: {a.get('description') or ''}" for a in req["scope_areas"])
    issues = [f"- {i['type']}: {i['description']}" for i in record.get("issues", []) if not i.get("resolved")]
    content.append({"type": "text", "text":
                    f"RFP: {req.get('title')} ({req.get('solicitation_number')})\nScope areas:\n{areas}\n"
                    f"Each reference must include: {', '.join(str(x) for x in req.get('required_fields') or [])}\n"
                    f"Page limit: {req.get('page_limit_per_reference') or 'one page'}\n\n"
                    f"Known issues on this record (handle per the rules):\n" + ("\n".join(issues) or "- none") +
                    f"\n\nWrite the reference narrative for contract {cid}."})
    resp = llm.create(task="draft", system=SYSTEM, messages=[{"role": "user", "content": content}],
                      max_tokens=16000, project_id=proj["id"])
    narrative, notes = split_notes(resp)
    claims = _claims_from({"content": narrative}, docs_meta, cid, doc_texts)
    if not any(not cl["structure"] for cl in claims):
        # An empty draft has nothing to review, so it would pass the gate without a single decision.
        raise llm.LLMError(f"The agent returned no narrative for {cid}. Try drafting again.")
    contract_flags = []
    draft_text = " ".join(cl["text"] for cl in claims)
    for j, i in enumerate(x for x in record.get("issues", []) if not x.get("resolved")):
        if i["type"] in ("stale_record",):
            continue
        f = {"id": f"{cid}:issue{j}", "type": i["type"], "severity": i["severity"],
             "text": i["description"], "evidence": i.get("evidence", [])}
        # A disputed figure only matters to this volume if the draft actually uses it. Contact, CPARS,
        # consent and scope issues always matter, because the reference itself depends on them.
        if i.get("severity") == "info":  # shown on the draft as context; no decision needed
            f["resolved"] = {"action": "noted", "by": "agent", "at": time.time(), "note": "Information only."}
        elif i["type"] in ("conflict", "unsupported_claim") and not _uses_disputed_figure(i, draft_text):
            f["resolved"] = {"action": "not_used", "by": "agent", "at": time.time(),
                             "note": "The draft doesn't use the disputed figure. It stays flagged in the library."}
        contract_flags.append(f)
    return {"contract_id": cid, "title": record.get("title"), "claims": claims, "contract_flags": contract_flags,
            "sources": docs_meta, "agent_notes": notes}


def _uses_disputed_figure(issue: dict, draft_text: str) -> bool:
    """True if any number quoted from an old proposal write-up in this issue appears in the draft."""
    figures = set()
    for ev in issue.get("evidence", []):
        if "prior_proposal" in (ev.get("source_doc") or ""):
            figures |= {n["raw"] for n in key_numbers(ev.get("quote", ""))}
    if not figures:  # can't tell which figure is disputed: keep it in front of the reviewer
        return True
    text = _PLACEHOLDER.sub("", draft_text)
    return any(re.search(rf"(?<![\d.]){re.escape(f)}(?![\d])", text) for f in figures)


def run_drafts(store: TenantStore, proj: dict) -> dict:
    records = {r["contract_id"]: r for r in cached_records(store)}
    sel = [cid for cid in proj["selection"] if cid in records]
    if not sel:
        raise ValueError("Pick at least one contract first.")
    with ThreadPoolExecutor(max_workers=3) as ex:
        drafts = list(ex.map(lambda cid: draft_contract(store, proj, cid, records[cid]), sel))
    proj["drafts"] = {d["contract_id"]: d for d in drafts}
    proj["draft_order"] = sel
    proj["stage"] = "draft"
    # Carry earlier human decisions forward where the figure and its source document are unchanged.
    from . import memory
    carried = {"checks": 0, "figures": 0, "issues": 0, "contacts": 0}
    for d in drafts:
        for k, v in memory.apply(store, proj, d).items():
            carried[k] += v
    proj["carried_over"] = carried
    if any(carried.values()):
        projects.log(proj, "agent", f"Reused earlier reviews: {carried['checks']} statement checks, {carried['issues']} record "
                                    f"decisions and {carried['contacts']} contacts (same facts, unchanged sources).")
    n_claims = sum(1 for d in drafts for c in d["claims"] if not c["structure"])
    n_flags = sum(1 for d in drafts for c in d["claims"] for f in c["flags"]) + sum(len(d["contract_flags"]) for d in drafts)
    projects.log(proj, "agent", f"Drafted {len(drafts)} references: {n_claims} statements, {n_flags} items need a decision.")
    return proj


def recheck_claim(claim: dict) -> None:
    _check_claim(claim)
