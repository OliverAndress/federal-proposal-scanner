# User test P2: program manager (SYNTHESIZED PARTICIPANT)

> **Synthesized participant.** The instructor approved synthesized participants for this project. This session was run by an AI agent role-playing the persona below. It used the real prototype (real Claude model, cached outputs) through a scripted browser, viewed every screen as screenshots, and checked the agent's claims against the source files. No real person took part.

**Persona:** Marcus Bell is a program manager at Meridian with 12 years in delivery. He runs the NTRA GovCloud contract (c02) and oversaw the FBA FedRAMP/ATO work (c06). He reads email on his phone, and his patience for vague requests from the proposal team is low.

## Session summary

- **Library.**
  - The **99.99% vs 99.95%** conflict on c02 was right, and Marcus checked it himself. Even a status report dated *before* the old write-up says 99.95% since go-live, so 99.99% was never true.
  - The **retired contact** on c06 was flagged accurately, with no invented successor.
  - The summary "**0 proposal-ready**" read as crying wolf.
  - c02 had two "Decide" flags for the same problem.
- **Follow-up emails** were the weakest part:
  - The c02 email asked for status reports already on file.
  - It asked the CPARS question twice, though PMs don't hold CPARS; Contracts pulls them.
  - The c06 email restated the former PM's own memo back to the PM.
  - The c06 email suggested contacting the contracting office at the **agency issuing this RFP**.
  - Neither email had a recipient, a name or a reply-by date.
  - Stating decisions ("we'll use 99.95%") instead of asking was good.
- **Search & score.**
  - c06 was **pre-selected** in the top 3 even though it has no valid reference contact.
  - The coverage-gap note (no Azure Government operations; ITIL weak on cloud ops) was sharp and correct.
- **Drafts.** The c02 and c06 drafts were accurate and cautious:
  - c02 used 99.95% only and said "inputs to" the ATO rather than claiming to own it.
  - c06 left the contact as NEEDS INPUT.
  - **But** one c02 statement quoted a CPARS weakness and dropped the same sentence's "the contractor has since added those checks", and nobody had to review it.
  - The c02 draft also leaned toward negatives and left out strengths on file. One date read like a database field ("06-20").
- **Source panel** worked, but shows raw Markdown, and a number check highlights a whole block.
- **Review.** All record questions go to the proposal manager, though only a PM or Contracts can answer some of them.

## Observations

Severity: 3 = could cost the bid or make PMs ignore the tool · 2 = slows people down or erodes trust · 1 = cosmetic, or something that works well.

| Task | Observation | Severity | Suggested change |
|---|---|---|---|
| Library | c02 conflict and c06 retired contact are flagged correctly, with sources | 1 (works) | Keep |
| Library | Two "Decide" flags for one problem (99.99%) | 1 | Merge flags about the same claim |
| Library | "0 of 10 proposal-ready", including the gold-standard contract | 2 | Separate "can't use until fixed" from "use with a note" |
| Library | Contact line doesn't show it was reconfirmed; a stale contact is still shown plainly | 1 | Show the last-confirmed date; mark stale contacts |
| Follow-up c02 | Asks for status reports that are already on file | 3 | Tell the agent what's on file; ask only for what's missing |
| Follow-up c02 | Same CPARS question twice; PMs don't hold CPARS | 2 | One yes/no question; route CPARS pulls to Contracts |
| Follow-up c02 | Misses the one question the PM can close (ITIL evidence for scope c) | 3 | Turn coverage gaps into specific PM questions |
| Follow-up c06 | Restates the PM's own memo; goes to the PM when the memo routes the step to Contracts | 3 | Route by role; cite the note instead of restating it |
| Follow-up c06 | Suggests contacting the contracting office of the agency issuing this RFP | 3 | Warn when the reference agency is the RFP's agency |
| Follow-ups | No recipient, no name, no reply-by date | 2 | Fill the recipient; add a reply-by date; number the yes/no questions |
| Search & score | c06 pre-selected despite a blocking "no verified reference" | 3 | Don't pre-select it; show it as conditional |
| Draft c02 | Accurate: 99.95% only, no ATO overclaim, correct counts and dates | 1 (works) | Keep |
| Draft c02 | Quotes a CPARS weakness and drops "the contractor has since added those checks"; nobody reviews it | 3 | Flag citations that leave out a corrective action in the source |
| Draft c02 | Includes a negative detail; leaves out strengths on file | 2 | Balance: include strengths on file |
| Draft c02 | "concluded on 06-20 (2025 report)" | 1 | Write dates as "June 20, 2025" |
| Draft c06 | "26 ATO packages by Feb 2025" undersells the final total; system list over-generalized | 1 | Ask the PM for closeout totals; keep system counts |
| Draft | Placeholder highlight runs into headings | 1 | Split at headings |
| Source panel | Raw Markdown; number checks highlight a whole block | 2 | Render tables; highlight the figure |
| Review | All record questions go to the proposal manager | 3 | "Ask the PM / Contracts" from the card; log the answer |
| Review | Number checks confirm the text matches the text, not that the number is still current | 2 | Let the PM confirm their contract's figures in one table |
| Review | "7 (3.3%)" skips the 7; "12" in "12-month" treated as key | 1 | Fix number extraction |

## Debrief (in character)

- **Trusted least:** the emails, because each one wasted a question. Next least, statements marked "done" that nobody reviews, like the truncated CPARS quote.
- **Waste of time:** the proposal manager confirming stable facts (contract value, application count) one at a time. Missing: checks on whether numbers are still *current*, on quoted negatives, and on what the narrative left out.
- **One at a time or a table:** a table for the PM, who knows the numbers. One at a time for the proposal manager, who doesn't.
- **Where the agent could act alone:**
  - dropping marketing numbers that no primary record supports;
  - filling in fixed contract facts;
  - drafting the CPARS request to Contracts;
  - sending internal yes/no confirmation requests, as long as they're logged.
  - **Never:** contacting a government agency, or choosing a reference that has no verified contact.
- **More or less trust than today's copy-paste:** more on numbers, since today's process put 99.99% into a 2024 bid. The same or less on completeness and tone.

## Top 3 changes

1. Make PM follow-ups file-aware, RFP-aware and routed by role (PM vs Contracts), with a recipient, a reply-by date and yes/no questions. Warn about contacting the RFP's own agency.
2. Bring the PM into Review for record questions and number currency, and log who answered.
3. Catch selective quoting and risky defaults: flag dropped corrective actions, show unused strengths, and don't pre-select a contract with no verified contact.
