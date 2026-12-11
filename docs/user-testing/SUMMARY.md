# User testing: what we learned and what we changed

Two formative sessions with **synthesized participants** (approved by the instructor). Each was run by an AI agent
playing a persona on the real prototype, with the real model, through a scripted browser. The agents read every screen as a
screenshot and checked the agent's claims against the source files. Full notes:
[P1 proposal manager](P1-proposal-manager.md) · [P2 program manager](P2-program-manager.md).

## What worked (keep)

- **The library check found every planted problem**, each with a highlighted source passage. Both participants called it the strongest screen.
- **Intake was verifiable in under a minute**, because each rule links to the RFP sentence it came from.
- **Code-decided eligibility and the size-bias note.** The biggest contract ranked low, and participants saw why.
- **Drafts were honest:**
  - they used 99.95%, never 99.99%;
  - they left out the unsupported "60% faster detection" claim;
  - they made no ATO overclaim;
  - placeholders appeared instead of invented contacts.
- **The agent's notes to the reviewer** were "the most trustworthy part of the product".

## What we changed

| Finding (severity) | Change | Where |
|---|---|---|
| The Word file carried the internal source log and reviewer notes (3) | The volume file contains only the references, one per page. The source log is a separate CSV marked internal. | `export.py` |
| Literal `####`, run-together fields, odd dates in the export (2) | Clean field lines, real bullets, dates written as "June 30, 2026" | `export.py`, draft prompt |
| Download allowed before the human checklist was done (2) | The file is stamped DRAFT FOR INTERNAL REVIEW until the submission checklist is ticked; the checklist is saved on the server | `export.py`, `app.py`, `app.js` |
| References over the one-page limit, never checked (3) | Length check per reference blocks export (confirm it fits in Word, or shorten it); draft prompt limited to 400 words | `review.py`, `drafting.py` |
| A "To be provided" contact passed the gate (3) | Export requires a contact with email and phone. A reviewer can add one, with a logged basis, and it is styled as human-supplied. | `review.py`, `app.js` |
| Placeholders bundled with headings: Remove deleted a heading (3) | Headings and labels are split off as structure; Remove/Edit touch only the placeholder | `drafting.py` |
| A weakness quoted without the source's fix ("…has since added those checks") (3) | New flag, **Leaves out the fix**, when the cited sentence states a corrective action the statement omits; the prompt asks for balance | `drafting.py` |
| CPARS ratings never checked (2) | Ratings (Exceptional … Unsatisfactory) are checked against the cited CPARS text like numbers | `drafting.py` |
| A contract with no valid contact was pre-selected (3) | Contracts with an open contact or partner-consent problem aren't pre-selected and show "Not pre-selected" with the reason | `matching.py`, `app.js` |
| Contacting the RFP's own agency risked a procurement-integrity issue (3) | "Same agency as this RFP" warning in search & score and in follow-up emails | `matching.py`, `records.py` |
| Follow-ups asked for files already on file, went to the wrong role, had no recipient or date (3) | Emails have a recipient, a reply-by date, numbered yes/no questions and a "What we already have" line. CPARS and contacts go to Contracts; delivery facts go to the PM. Coverage gaps become questions. | `records.py` |
| No way to ask the PM from Review (3) | "Draft a question to the PM or Contracts" on record-issue, placeholder and required cards | `app.js` |
| Only "handled" or "drop" for an unresolved contact (2) | **Waiting on someone** state: logged, still blocks export, shown on Submit | `review.py`, `app.js` |
| Number cards for fragments had no context; rubber-stamping (2) | Short statements show the text leading into them; the number is highlighted inside the source passage | `app.js` |
| Participants asked for a per-reference table (P1 and P2) | **Table view** of checks with the cited passage beside each row; each row unlocks only after it has been on screen; still no "approve all" | `app.js` |
| "0 of 10 proposal-ready" and duplicate issues caused alarm fatigue (2) | "Only an interim CPARS" is an info note (it doesn't affect health); one flag per problem; "Usable, with notes" status | `records.py` |
| Disputed figures the draft doesn't use still needed a decision | Set aside automatically ("Not used here"), but still flagged in the library | `drafting.py` |
| Trivial checks ("12-month", "10:00 PM", "June 30") (1) | Durations, times and days of the month are no longer key numbers | `grounding.py` |
| "Work must run on or after" misstated the rule (2) | "Ongoing, or completed on or after" | `app.js` |
| Progress total kept growing; queue rows unlabeled (1) | Progress counts items; rows are prefixed R1/R2/R3 | `app.js` |

## Not changed (and why)

- **The PM confirms their own numbers in one table ("true and current").** It's a strong idea, but it needs PM accounts and notifications. It's on the roadmap; for now, "Draft a question to the PM" covers it.
- **Model-based wording check** ("the final full month" vs "next-to-last"). The review card now tells reviewers to read the wording as well as the figures. An automated wording check is future work.
- **Rendering Markdown tables in the source panel.** Pipes are softened and numbers are highlighted inside the passage, but tables are not fully rendered.

## Effect on review workload (measured by `scripts/evaluate.py`)

| Version | Review items per reference | Statements with a source | Numbers found in their source | Traps caught |
|---|---|---|---|---|
| First real run | ~26 (each number confirmed separately) | 82% | 94% | 11/11 |
| Numbers grouped per statement; agent notes split out | 17.3 | 84% | 98% | 11/11 |
| Lead-in phrases, smarter conflict check | 14.3 | 88% | 100% | 11/11 |
| After user-testing fixes (more checks: ratings, selective quotes, contacts, length) | 19.5 | 85% | 100% | 11/11 |
| Tightened drafting (no tables, date lead-ins, 320-word drafts) | **12.5** | **94%** | **100%** | **11/11** |
