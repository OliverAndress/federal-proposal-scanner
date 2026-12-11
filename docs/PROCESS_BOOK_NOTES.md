# Process book material: prototype, evaluation, user testing

Ready-to-adapt content for the process book sections the brief asks for. All numbers come from
`scripts/evaluate.py` runs with the real model (Claude Sonnet 5.5) on the synthetic data.

## 1. Technical case: are the inferences possible?

**Yes, consistently.** We planted 11 problems in a fictional contractor's records (`data/TRAPS.md`) and ran
the full agent three times from scratch:

| | Run A | Run B | Run C |
|---|---|---|---|
| Planted problems caught | 11/11 | 11/11 | 11/11 |
| Unsupported numbers that reached a draft unflagged | 0 | 0 | 0 |
| Drafted numbers found in the text they cite | 100% | 100% | 99% |

The final version (after user testing) also caught 11/11. In that version:
- 94% of drafted statements cite a source;
- 100% of key numbers and CPARS ratings appear in the passage they cite;
- review takes about 13 items per reference.

**What the agent does on its own:**
- reads every document and builds a structured record per contract;
- extracts the RFP's rules with quotes;
- runs a tool-using search loop: it searches each scope area, searches again where evidence is thin, opens records and scores relevance;
- writes cited drafts.

**What code decides, so the model can't get it wrong:**
- whether a quote really exists in its source;
- whether each number in a draft appears in the passage it cites (exact match: 99.99% ≠ 99.95%);
- recency and size eligibility;
- whether export is allowed.

**What people decide:**
- the RFP checklist;
- which references to use;
- every flagged item and every key number;
- contacts and partner consent;
- the final submission.

## 2. Financial case: measured, not estimated

| Step | When | Tokens (in / out) | Cost |
|---|---|---|---|
| Library check | Once per contract, re-run only when its files change | ~7.8k / 5.2k per contract | **$0.068 per contract** |
| RFP intake | Per RFP | 5.8k / 2.6k | $0.04 |
| Search & score (agent loop, 3–4 turns) | Per RFP | 54k / 3.5k | $0.14 |
| Draft (one reference, with citations) | 3 per RFP | 11k / 3.9k | $0.06 each |
| **Total per RFP** | | **~93k / 18k** | **$0.36–0.38** |

- The deck estimated about $0.60 per RFP; the measured cost is **$0.36–$0.38**.
- A 100-contract library costs about $6.80 to check once.
- At $299/month for up to 2 RFPs, model cost is under 0.5% of revenue. The ROI case rests on the 18 → 4 hours saved per volume, not on model cost.
- Prices used: $2 / $10 per million input/output tokens, from Anthropic's pricing page.

## 2b. Long-term value: it gets faster with use (guest professor's question)

The library check gives value on day one, before any RFP. After that, every human decision is remembered for that
company:
- a confirmed figure, tied to the exact source document and a fingerprint of its contents;
- a contact a reviewer supplied;
- a written decision on a record issue.

A later volume reuses a confirmation **only if the same figure, in the same wording, comes from the same unchanged source**.
An independent check found that matching on the figure alone could carry a swapped CPARS rating, so the surrounding
words must match too. If the file
changed, the figure is checked fresh. Each carried item shows who confirmed it, when and for which RFP, and the reviewer
can send it back with one click. Carried contacts expire after 90 days.

**Measured on a real RFP:** after reviewing the FBA-27 volume, Meridian started a second volume for the U.S. House's
H-TAP solicitation. The agent pre-selected only c01, its one strong match for the House's scope. c09 waits for the
partner's consent, and weaker matches are left for a person to add. Review dropped from **14 to 10 items** (29% fewer),
because **4 of c01's 12 statement checks** carried over. A figure carries only if a person confirmed it in the same
wording (the label and words around it), from the same unchanged file. The saving grows as more of the library has been reviewed. In the best case (same
contracts, same facts), a second volume went from 24 items to 1.

## 2c. Real government language (professor's "example calls")

The second RFP is a **verbatim excerpt of a real public solicitation**: U.S. House of Representatives, OAM25035S,
House Technology Alliance Program (H-TAP), Amendment 0004 (`data/rfps/HOUSE-OAM25035S.md`). Its rules differ from our
fictional RFP:
- three references within **three** years;
- no dollar threshold ("similar scope and size");
- required fields including number of clients served and annual dollar value;
- no page limit on references.

The agent extracted every rule correctly, with each quote verified against the House text. Because the RFP doesn't letter
its scope areas, the agent derived five from the statement of work (Tier 1 service desk, Tier 2/3 support, surge
scalability, nationwide support, end-user services). The export gate followed the House's own rules: it required a
phone number but not an email, and applied no page limit.

## 3. Prototype details (deliverables)

- **Repo:** see README.md. Setup takes about 5 minutes.
- **Demo:** `docs/demo/demo-80s.mp4` (about 75 seconds, captioned; the real House RFP as Meridian's second volume). `docs/demo/demo.mp4` is the full walkthrough.
- **Screens:**
  - Contract library (between bids)
  - 1 Intake
  - 2 Search & score
  - 3 Draft
  - 4 Review (one at a time, or as a table)
  - 5 Submit
- **Data:** a fictional contractor (Meridian, 10 contracts, 50 files), a second company (Northwind) to show isolation, and a fictional RFP modeled on standard FAR Part 15 Sections L and M.

## 4. Iterations (the "how decisions unfolded" story)

1. **First real run:** every trap caught, but review meant confirming every number separately: about 26 items per reference, or 120 clicks per volume. That contradicted our own "only ask for attention when it matters" principle.
2. **Grouped checks by statement.** All the numbers in one statement are checked together against the one passage they cite. The agent's notes to the reviewer were moved out of the narrative. Result: 17 items per reference.
3. **Stopped flagging connecting phrases** ("Operations include …") and taught the conflict check that "above 98%" isn't contradicted by 98.9%. Result: 14 items per reference.
4. **Two synthesized user tests** found the export unsafe to submit. It contained internal notes, a "To be provided" contact passed the gate, and pages ran over the limit. They also found a quote that dropped a CPARS corrective action, and a risky default pick.
5. **Fixed all severity-3 findings** (see `docs/user-testing/SUMMARY.md`) and added a table view that both participants asked for. Then we tightened drafting. Result: 12.5 items per reference, with stronger checks than before.
6. **Independent verification:** a separate agent re-ran the scenarios against the fixes before the demo was recorded.
7. **Answered the remaining feedback:**
   - *Gets better with use (guest professor):* added review memory, which carries over earlier human confirmations only when the source is unchanged.
   - *Example calls (professor):* added a real House solicitation as a second RFP.
   - Re-verified with a separate agent, then re-recorded the demo as an 80-second cut.

## 5. Consequence scanning → interaction design (where each risk is handled)

| Risk | Design response in the prototype |
|---|---|
| Automation bias (rubber-stamping) | No "approve all"; per-statement checks unlock only after the source is shown; very fast confirmations are flagged; the median review time goes into the source log |
| Invented or inflated numbers | Exact number match against the cited passage; unsupported numbers block export |
| Selective quoting / unfair framing | "Leaves out the fix" flag; the draft prompt requires balance; adverse CPARS ratings stated as written |
| Bias toward big, prestigious contracts | Contract value hidden from the agent when scoring; bias note shows where the largest contract ranked |
| Using data without permission (teaming partners) | Partner-data flag blocks export; such contracts aren't pre-selected |
| Procurement integrity | Warning when a reference's agency is the agency issuing the RFP |
| Cross-customer data leakage | Per-tenant storage and index; a test proves a Northwind phrase never appears in Meridian's search |
| Agent acting outside its role | It never sends email or contacts anyone; every follow-up is a draft a person sends |
| Impact on PM workload | Follow-ups ask only for what's missing, are routed by role, and have numbered yes/no questions |

## 6. Reflection on AI use (what worked, what didn't, what we learned)

**What worked:**
- **Building the prototype with Claude** (Claude Code style agents): a working app, synthetic data and evaluation in about a day.
- **Using separate agents as checkers:** an independent reviewer caught that our first real API call would have failed (Sonnet 5.5 doesn't accept forced tool selection), plus several holes in the review gate.
- **Synthesized participants:** given a persona and real screenshots, they found issues we hadn't, such as a dropped corrective action in a CPARS quote and a procurement-integrity risk in an email.
- **Planting traps in the data and measuring catch rate.** This was more convincing than demoing happy paths, and it showed regressions immediately when we changed prompts.

**What didn't:**
- **Synthetic users are not real users.** They are thorough and patient in ways people aren't, and their timing data is meaningless. We label every synthesized session as such, and we treat their findings as hypotheses to check with real proposal managers.
- **More checks made more work.** Adding CPARS rating and selective-quote checks raised review load from 14 to 19.5 items per reference, until we tightened drafting.
- **Prompt changes invalidate cached outputs.** Every iteration had to be re-evaluated, which is why the evaluation script matters.

**What we learned about better use:**
- Keep facts in code and judgment in the model.
- Measure with an answer key.
- Have a different agent check each agent's work.
- Every rule we added to protect against automation bias had a cost in reviewer attention, so the design question was always *which* checks deserve a person's time.
