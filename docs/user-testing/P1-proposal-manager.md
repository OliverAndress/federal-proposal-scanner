# User test P1: proposal manager (SYNTHESIZED PARTICIPANT)

> **Synthesized participant.** The instructor approved synthesized participants for this project. An AI agent role-played the persona below. It used the real prototype (real Claude model, cached outputs) through a scripted browser, viewed every screen as screenshots, checked extracted facts against the RFP and source files, and opened the exported Word file. No real person took part. Timing figures come from scripted pacing, not human behavior.

**Persona:** Dana Whitfield, proposal manager at Meridian Federal Solutions (240 people). She has run past performance volumes for 8 years. She distrusts AI since a vendor tool invented a metric that an evaluator caught. The RFP is due in 5 weeks, with three other volumes in flight. She's careful, but busy, and cuts corners when the tool lets her.

## Session summary (about 130 UI actions; about 95 of them in Review)

- **Library:** every planted issue was found, with clickable, highlighted evidence. It also caught a second partner-consent issue (the Atlas point of contact) that Dana hadn't considered. But **0 of 10 were "proposal-ready"**: 9 of 10 carried "only an interim CPARS", and duplicate issues added noise.
- **Intake:** every value matched the RFP, and each source link highlighted the right sentence. Checking took under a minute. The label "Work must run on or after" misstated the rule ("ongoing, or completed on or after").
- **Search & score:**
  - Eligibility (decided by code) and the size-bias note worked.
  - The agent **pre-selected c06**, which its own library said had no verified reference.
  - The Draft button sat above the table, so references could be drafted without opening a single row.
- **Draft:** honest. It used 99.95% and never 99.99%, left out the MTTD claim, and the agent's notes explained every omission ("the most trustworthy part").
- **Review:**
  - Placeholders were bundled with the next heading, so "Remove" deleted a heading and editing left literal `#### Key results` behind.
  - A "To be provided" contact **passed the gate**.
  - A stale-contact flag could only be "handled" or "dropped", with no "pending" option.
  - Number cards for fragments ("100%") had no context, and that's where rubber-stamping happened.
  - The source highlight covered whole tables.
  - One real error was in the *wording*, not a number ("the final full month" where the source says next-to-last). The number check would have passed it.
  - CPARS ratings, the thing evaluators compare first, were not checked.
- **Submit / Word file:**
  - **42 pages**, because the internal source log was attached to the volume.
  - Literal `####` markers, a missing heading, and header fields run together.
  - Two references overflowed one page; the RFP says excess pages aren't evaluated.
  - Download was enabled while the human checklist was unchecked.
  - Verdict: *"Would I submit it? No. Would I use it as a starting draft? Yes."*

## Observations

| Task | Observation | Severity | Suggested change |
|---|---|---|---|
| Library | Every planted issue found, with highlighted evidence | — (works) | Keep |
| Library | 0 of 10 ready; "interim CPARS" on 9 of 10; alarm fatigue | 2 | Make interim CPARS an info note; let clean contracts read "ready" |
| Library | Duplicate issues for the same fact | 2 | De-duplicate by claim/figure |
| Library | Cramped table; raw Markdown in quotes; first visit is unscanned | 1 | Widen; strip Markdown; show last-checked date |
| Intake | Every value right; source links exact | — (works) | Keep |
| Intake | "Work must run on or after" misstates "ongoing, or completed on or after" | 2 | Rename the label; link to the dated sentence |
| Search & score | c06 pre-selected despite no verified reference; Draft button above the table | 3 | Don't pre-select blocked contracts; move the button below the table |
| Search & score | Code-decided eligibility and the size-bias note | — (works) | Keep |
| Draft | 99.95% only, MTTD left out, agent notes explain omissions | — (works) | Keep |
| Review | Placeholders bundled with headings; Remove deleted a heading; edits left `####` | 3 | Keep headings as structure; Remove/Edit touch only the placeholder |
| Review | "To be provided" contact passed the gate | 3 | Validate required fields (contact name, email, phone) at the gate |
| Review | Only "handled" or "drop" for an unresolved contact | 2 | Add "waiting on someone": still blocks export |
| Review | Fragment number cards ("100%") have no context; rubber-stamping happened here | 2 | Show the surrounding sentence; highlight the number in the source |
| Review | Wording error ("final full month") would pass the number check | 2 | Tell reviewers to read the wording; consider a wording check |
| Review | Trivial numbers ("10" from 10:00 PM, "12-month", "15 days") | 1 | Skip time and duration descriptors |
| Review | CPARS ratings never checked | 2 | Add a ratings check against the CPARS |
| Review | Progress total keeps growing; queue rows don't name the reference | 1 | Count queue items; prefix rows with the reference number |
| Submit | Source log (internal notes) attached to the Word volume, 42 pages | 3 | Separate files; the volume contains only references |
| Submit | References overflow the one-page limit; never checked | 3 | Estimate length; warn in review and submit |
| Submit | Literal `####`, header fields run together, "- " bullets, odd dates | 2 | Field lines, real bullets, normalized dates |
| Submit | Download enabled with the human checklist unchecked | 2 | Watermark DRAFT until the checklist is ticked |

## Debrief (in character)

- **Trusted least:** the export and the "ready" checkmarks. The content was honest, but the gate called it ready with "To be provided" in it, and the file carried internal notes. The c06 recommendation also lowered trust.
- **Waste of time / missing:**
  - Wasted: time and duration numbers, a "No source" flag on a heading, and acknowledging "interim CPARS" three times.
  - Missing: a CPARS ratings check, a wording check and a page-length check.
- **One at a time or a table:** a per-reference table, with each statement, its number and the source cell highlighted, confirmed row by row with no "approve all". Fragments without context are where she stopped reading.
- **Where the agent could act alone:** the library check between bids, drafting follow-ups (she sends them), intake extraction with source links, and batch confirmation of numbers that appear word for word in a CPARS table (with spot checks). **Never:** picking references, deciding about contacts or partner consent, or producing the file that goes to the Government.

## Top 3 changes

1. Make the export submittable: separate source log, clean formatting, a page per reference, a length warning, and DRAFT until the human checklist is done.
2. Make placeholders and required content safe at the gate: headings stay structure, required fields are validated, a "waiting on" state exists, and human-attested text is styled differently.
3. Make checks worth the time: show context, highlight the number in the source, drop trivial numbers, add a CPARS ratings check and a table view. Don't pre-select blocked contracts.
