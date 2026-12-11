"""Export the approved volume (Markdown, Word) plus a source log of every claim and decision."""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime

from .review import gate


def _ts(t):
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M") if t else ""


def _final_text(d: dict) -> str:
    return "".join(c["text"] for c in d["claims"] if not c["removed"])


def markdown(proj: dict) -> str:
    req = proj["requirements"] or {}
    out = [f"# Volume III — Past Performance\n",
           f"**Solicitation:** {req.get('solicitation_number','')} — {req.get('title','')}\n"]
    for i, cid in enumerate(proj.get("draft_order", []), 1):
        d = proj["drafts"][cid]
        out.append(f"\n## Reference {i}\n")
        text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", _fmt_date, _clean_inline(_final_text(d)))
        out.append(re.sub(r"(?m)^[ \t]*[-*•][ \t]*\n", "", text).strip() + "\n")  # drop bullets left empty by removals
    return "\n".join(out)


def source_log(proj: dict) -> list[dict]:
    rows = []
    for cid in proj.get("draft_order", []):
        d = proj["drafts"][cid]
        for f in d["contract_flags"]:
            r = f.get("resolved") or {}
            rows.append({"contract_id": cid, "statement": f"[record issue] {f['text']}", "sources": "",
                         "numbers": "", "decision": r.get("action", "open"), "decided_by": r.get("by", ""),
                         "note": r.get("note", ""), "at": _ts(r.get("at"))})
        for c in d["claims"]:
            if c["structure"]:
                continue
            srcs = " || ".join(f"{x['doc_id']}: \"{x['cited_text'].strip()[:300]}\"" for x in c["citations"])
            nums = "; ".join(
                (f"{n['raw']} ✓ {n['confirmed']['by']} {_ts(n['confirmed']['at'])}" + (f" (carried from {n['confirmed'].get('rfp')}, source unchanged)" if n['confirmed'].get('carried') else "")) if n.get("confirmed") else f"{n['raw']} (unconfirmed)"
                for n in c["numbers"])
            decisions = [f.get("resolved") for f in c["flags"] if f.get("resolved")]
            rows.append({"contract_id": cid, "statement": c["text"].strip(), "sources": srcs or "(none)",
                         "numbers": nums,
                         "decision": "removed" if c["removed"] else ("; ".join(f"{f['type']}→{f['resolved']['action']}"
                                                                           for f in c["flags"] if f.get("resolved")) or "kept as cited"),
                         "decided_by": ", ".join(sorted({x["by"] for x in decisions})),
                         "note": " | ".join(x.get("note", "") for x in decisions if x.get("note")),
                         "at": _ts(max((x["at"] for x in decisions), default=None))})
    return rows


def source_log_csv(proj: dict) -> str:
    rows = source_log(proj)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["statement"])
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def _clean_inline(t: str) -> str:
    t = re.sub(r"\[(?:CONFLICT|NEEDS?[ _-]?INPUT|SELF[ _-]?REPORTED)[^\]]*\]?", "", t, flags=re.I)
    return re.sub(r"[ \t]{2,}", " ", t)


def _fmt_date(m):
    try:
        return datetime.strptime(m.group(0), "%Y-%m-%d").strftime("%B %-d, %Y")
    except ValueError:
        return m.group(0)


def _blocks(text: str) -> list[tuple[str, str]]:
    """Turn the approved Markdown into (kind, text) blocks: heading, field, bullet, para."""
    out = []
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", _fmt_date, text)
    # Field labels written inline ("**Role:** Prime **Total value:** ...") each get their own line.
    text = re.sub(r"\s+(?=\*\*[A-Z][^*\n]{1,40}:\*\*)", "\n", text)
    for line in text.split("\n"):
        line = line.rstrip()
        if not line.strip() or re.match(r"^\s*[-*•]\s*$", line):  # blank, or a bullet whose statement was removed
            continue
        m = re.match(r"^\s*(#{1,6})\s+(.*)", line)
        if m:
            out.append(("h" + str(min(len(m.group(1)), 4)), m.group(2).replace("**", "").strip()))
        elif re.match(r"^\s*[-*•]\s+", line):
            out.append(("bullet", re.sub(r"^\s*[-*•]\s+", "", line)))
        elif re.match(r"^\s*\*\*[^*]{1,40}:\*\*", line):
            out.append(("field", line.strip()))
        else:
            out.append(("para", line.strip()))
    return out


def _runs(p, text):
    for j, part in enumerate(re.split(r"\*\*", text)):
        if part:
            r = p.add_run(part)
            r.bold = j % 2 == 1


def docx_bytes(proj: dict) -> bytes:
    """The volume only: one reference per page, no internal notes. The source log is a separate file."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    st.paragraph_format.space_after = Pt(4)
    # One page per reference (RFP L.8.5): 1-inch margins and tight heading spacing, still 11 pt single-spaced.
    for name, before, size in (("Heading 1", 4, 14), ("Heading 2", 7, 12)):
        hs = doc.styles[name]
        hs.font.size = Pt(size)
        hs.paragraph_format.space_before, hs.paragraph_format.space_after = Pt(before), Pt(2)
    doc.styles["List Bullet"].paragraph_format.space_after = Pt(2)
    g = gate(proj)
    draft_mark = not g.get("human_checklist_done")
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
    if draft_mark:
        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = hp.add_run("DRAFT FOR INTERNAL REVIEW. Not for submission until the submission checklist is complete.")
        r.bold = True
        r.font.color.rgb = RGBColor(0xB3, 0x26, 0x1E)
    req = proj["requirements"] or {}
    for i, cid in enumerate(proj.get("draft_order", []), 1):
        d = proj["drafts"][cid]
        h = doc.add_paragraph()
        h.paragraph_format.space_after = Pt(0)
        # Break before the reference, not with a separate break paragraph: after a full page that
        # paragraph would spill over and leave a blank page.
        h.paragraph_format.page_break_before = i > 1
        r = h.add_run(f"Volume III Past Performance · {req.get('solicitation_number', '')} · Reference {i}")
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x6B, 0x70, 0x90)
        for kind, t in _blocks(_clean_inline(_final_text(d))):
            if kind.startswith("h"):
                doc.add_heading(t, 1 if kind in ("h1", "h2", "h3") else 2)
            elif kind == "bullet":
                _runs(doc.add_paragraph(style="List Bullet"), t)
            else:
                p = doc.add_paragraph()
                if kind == "field":
                    p.paragraph_format.space_after = Pt(1)
                _runs(p, t)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
