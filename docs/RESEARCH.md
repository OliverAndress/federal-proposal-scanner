# Research: Federal Past Performance Volumes, CPARS, and the Tool Landscape

Prepared 2026-12-09 for the class project (AI agent that helps small/mid-size federal contractors assemble the past performance volume). Facts carry an inline link. Items marked **[UNCERTAIN]** could not be confirmed from a primary source. Several page summaries were produced by the fetch tool rather than read in full, so verify any number you plan to quote.

## 1. Summary

- The federal buying cycle is public. Notices, solicitations and attachments appear on SAM.gov, and a free API exposes notices and attachment links ([SAM.gov Get Opportunities API](https://open.gsa.gov/api/get-opportunities-public-api/)). Discovery is therefore automatable.
- Past performance is a gate in most competitive source selections. Under the FAR Overhaul (RFO) text it must be evaluated unless the contracting officer documents why not, and it is separate from the responsibility determination ([RFO Part 15 guide](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)). Evaluators judge recency, relevance and quality, and an offeror with no relevant history gets a neutral rating, not a penalty (same source).
- The FAR is mid-rewrite. The RFO model deviation text is what agencies are applying; formal notice-and-comment rulemaking began in 2026 with proposed-rule batches in June and September ([Nixon Peabody](https://www.nixonpeabody.com/-/media/files/alerts/2026/09/far_council_releases_second_round_of_far_overhaul_proposed_rules.pdf)). Contractor performance information moved from old Subpart 42.15 to new **Subpart 42.11** ([RFO Part 42 guide](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)).
- CPARS is the official source for past performance information. PPIRS was retired in January 2019 and merged into CPARS ([Federal Register 2019-19362](https://www.govinfo.gov/content/pkg/FR-2019-09-10/html/2019-19362.htm)). Contractors can see their own evaluations and can export screens to Excel. I found no public CPARS API ([CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)).
- Past performance instructions vary widely. Large vehicles use points-based self-scoring (GSA OASIS+, Polaris). Agency IT buys use relevance and quality ratings that roll up into a confidence rating, and some send questionnaires directly to references. A tool needs a flexible requirements model, not one template.
- GovDash is the closest competitor and already links past performance to contract records and drafts from it ([GovDash](https://www.govdash.com/govdash-versus-other-govcon-software)). Gaps I could not rule out from public pages are listed in Section 7.
- The CIO-SP4 solicitation was canceled in January 2026 after years of protests, many about self-scoring and past performance evaluation ([Nextgov](https://www.nextgov.com/modernization/2026/02/nitaac-finally-pulls-plug-cio-sp4/411120/)). Self-scored submissions with errors carry real risk, which supports a verification-focused product.

## 2. How federal contracting works end to end

**Stage 1: Opportunity discovery on SAM.gov.** Notices (presolicitation, sources sought, combined synopsis/solicitation, solicitation) are posted on SAM.gov. The Get Opportunities API returns title, solicitation number, dates, set-aside, NAICS and PSC codes, contacts and attachment links, requires a free API key, and caps date ranges at one year ([API docs](https://open.gsa.gov/api/get-opportunities-public-api/)). The notice must be published at least 15 days before a solicitation is issued, with exceptions for commercial items ([FAR Subpart 5.2](https://www.acquisition.gov/far/subpart-5.2)). Many vehicles (GSA eBuy, agency-specific portals) are not on SAM.gov, so SAM alone is incomplete. **[UNCERTAIN: share of dollars via closed vehicles]**

**Stage 2: RFI / sources sought.** Agencies use these for market research and to decide on small business set-asides. FAR Subpart 5.2 says officials may respond to requests for information ([FAR 5.2](https://www.acquisition.gov/far/subpart-5.2)). Contractors usually answer with a capability statement and a few project examples. This is an early past-performance touchpoint that teams often reuse later.

**Stage 3: RFP release.** For non-commercial acquisitions above the simplified acquisition threshold, agencies must allow at least 30 days from issuance to proposal due date; R&D needs at least 45 days from notice ([FAR 5.203](https://www.acquisition.gov/far/subpart-5.2)). A bid/no-bid decision happens in the first days. A mid-size team then builds a compliance matrix from Sections L (instructions), M (evaluation factors) and the SOW/PWS.

**Stage 4: Questions and amendments.** Offerors submit written questions by a stated deadline, and the agency answers by amendment. OASIS+, for example, took questions through a portal with a stated cutoff ([OASIS+ cover letter](https://buy.gsa.gov/interact/system/files/OASIS_Plus_Final%20RFP_CoverLetter.pdf)). Amendments can change past performance rules, so the volume must be re-checked after each one.

**Stage 5: Proposal volumes.** Typical volumes are technical, management, past performance, and price. Within a 30-to-45-day window the team picks references, writes project narratives, requests customer sign-offs or questionnaires, and pulls CPARS reports. The week-by-week split is practitioner knowledge, not from a primary source. **[UNCERTAIN: no authoritative source on hours spent per volume; validate by interviewing 2-3 capture/proposal managers]**

**Stage 6: Evaluation.** A source selection board rates each factor. The RFO text lets the government consider the offeror's own information and other sources, and consider subcontractors and key personnel when relevant ([RFO Part 15](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)). Under the RFO second-round proposals, clarifications may be allowed throughout the process, including on adverse past performance ([Nixon Peabody](https://www.nixonpeabody.com/-/media/files/alerts/2026/09/far_council_releases_second_round_of_far_overhaul_proposed_rules.pdf)).

**Stage 7: Award, debrief, protest.** Unsuccessful offerors can request a debriefing, and can protest to GAO or the Court of Federal Claims. Protests against past performance evaluation are common; GAO generally defers to reasonable agency judgment and denies protests that amount to disagreement (see the *Mission Services* denial in Section 4).

## 3. The past performance volume

**Section L (instructions) typically asks for:**
- A set number of references (examples below range from 3 to 5 per domain or pool) with contract number, customer, value, period of performance and a relevance narrative.
- Recency limits, for example completed within five years of the proposal date, or ongoing with six months of performance ([OASIS+ sellers guide](https://www.gsa.gov/buy-through-us/products-and-services/professional-services/buy-professional-services/oasis-plus/sellers-guide/do-i-qualify-to-be-an-oasis-vendor)).
- Minimum size thresholds, such as an annualized value floor ([same source](https://www.gsa.gov/buy-through-us/products-and-services/professional-services/buy-professional-services/oasis-plus/sellers-guide/do-i-qualify-to-be-an-oasis-vendor)).
- Verification documents, for example FPDS reports, award documents and tagged SOW pages ([OASIS+ sellers guide](https://www.gsa.gov/buy-through-us/products-and-services/professional-services/buy-professional-services/oasis-plus/sellers-guide/do-i-qualify-to-be-an-oasis-vendor)).
- Sometimes a description of problems encountered and corrective actions, which the RFO text explicitly lets the RFP invite ([RFO Part 15, 15.104](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)).

**Section M (evaluation) typically uses:**
- **Recency and relevance.** The Air Force SBEAS RFP rated relevance as very relevant, relevant, somewhat relevant or not relevant ([GAO B-415716.22](https://www.gao.gov/assets/b-415716.22.pdf)). The RFO text says the government considers currency and relevance, source and context, and trends, and that the source selection authority decides relevance ([RFO Part 15](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)).
- **Quality.** SBEAS rated quality acceptable or unacceptable ([GAO B-415716.22](https://www.gao.gov/assets/b-415716.22.pdf)). Other solicitations pull CPARS ratings directly.
- **Confidence rating.** Relevance and quality roll up into substantial, satisfactory, neutral, limited or no confidence ([GAO B-415716.22](https://www.gao.gov/assets/b-415716.22.pdf)). Neutral is the result when no relevant history exists; the FAR says such an offeror cannot be rated favorably or unfavorably ([RFO Part 15, 15.202(c)(1)](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)). In SBEAS, however, neutral was treated as below the required level, which made the offeror ineligible ([GAO B-415716.22](https://www.gao.gov/assets/b-415716.22.pdf)).
- **Points-based alternatives.** OASIS+ and Polaris score projects numerically (Section 4).

**Past performance questionnaires (PPQs).** Some solicitations have the offeror send a form to each reference, who returns it directly to the government. In an NNSA Pantex/Y-12 PPQ, the offeror fills Section A, the reference rates 15 areas on the E/VG/S/M/U scale and emails the contracting officer, and the forms are protected as source selection information ([NNSA PPQ](https://www.energy.gov/sites/default/files/2020/11/f80/Sec%20L%20Attachment%20F%20-%20Past%20Performance%20Questionnaire%20%28PPQ%29.pdf)). Contrast with Services MAC and Polaris, where the offeror collects the signed form (J.P-4) and returns it with the proposal, and the form is used only when CPARS data is unavailable ([Services MAC draft L&M](https://buy.gsa.gov/interact/system/files/Services%20MAC%20DRAFT%20L%26M%20-%20Small%20Business%20%282%29.pdf)).

**Subcontractor and teaming references.** Services MAC allows past performance from the offeror or any proposed subcontractor, but subcontractor experience counts only with a conforming letter of commitment; joint venture experience may come from the venture or a member ([Services MAC draft L&M](https://buy.gsa.gov/interact/system/files/Services%20MAC%20DRAFT%20L%26M%20-%20Small%20Business%20%282%29.pdf)). Polaris scores only the work in the specific subcontract and verifies it as non-federal ([Polaris RFP](https://iquasar.com/wp-content/uploads/2023/08/PolarisSBPoolRFP47QTCB22R0001Amend0003.pdf)). The RFO text says to consider predecessors, key personnel and subcontractors when relevant, and evaluates a joint venture on its own record or, if none, on each party's ([RFO Part 15](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)).

**Common failure modes** (evidence is a mix of GAO decisions and inference):
- Narratives that echo requirement keywords without concrete detail. GAO upheld a neutral rating for exactly this in SBEAS ([GAO B-415716.22](https://www.gao.gov/assets/b-415716.22.pdf)).
- Missing or unsigned verification forms, which means points are not earned ([Polaris RFP](https://iquasar.com/wp-content/uploads/2023/08/PolarisSBPoolRFP47QTCB22R0001Amend0003.pdf)).
- Referencing the same project in more than one proposal when the rules forbid it; Polaris removes it from all proposals ([Polaris RFP](https://iquasar.com/wp-content/uploads/2023/08/PolarisSBPoolRFP47QTCB22R0001Amend0003.pdf)).
- Unsubstantiated claims, which cost credit in Services MAC; misleading information can eliminate the offer ([Services MAC draft L&M](https://buy.gsa.gov/interact/system/files/Services%20MAC%20DRAFT%20L%26M%20-%20Small%20Business%20%282%29.pdf)).
- Weak or negative CPARS that the contractor never rebutted **[UNCERTAIN: plausible, but I did not find a primary source quantifying this]**.
- Stale or non-relevant references chosen from memory rather than matched to the RFP **[inference]**.

## 4. Example public solicitations

SAM.gov notice pages did not render in my tools, so I used agency-hosted documents.

1. **GSA OASIS+ (final RFPs, June 2023).** Solicitation numbers 47QRCA23R0001 (small business) through 47QRCA23R0006 (unrestricted); offers could be submitted from July 15, 2023 through the OASIS+ Submission Portal ([cover letter](https://buy.gsa.gov/interact/system/files/OASIS_Plus_Final%20RFP_CoverLetter.pdf)). Offerors submit up to five Qualifying Projects per domain, each with a minimum average annual value set per domain. Completed projects must have ended within five years of a set date, and ongoing ones need six months of performance. Only relevant projects earn past performance credit, and a project averaging below 3.0 on a five-point scale is disqualified. GSA recommends self-scoring before submission ([sellers guide](https://www.gsa.gov/buy-through-us/products-and-services/professional-services/buy-professional-services/oasis-plus/sellers-guide/do-i-qualify-to-be-an-oasis-vendor)).

2. **GSA Polaris GWAC, Small Business Pool, RFP 47QTCB22R0001 (Amendment 0003).** Offerors submit three to five Primary projects of at least $250,000, plus up to three emerging-technology projects. Past performance is worth 20,000 of the available points, split across assessments. If CPARS ratings exist they must be submitted, and a Government-signed J.P-4 is used otherwise. An offeror with no record receives 10,000 points. Federal projects need FPDS reports and signed verification forms ([Polaris RFP PDF, third-party host](https://iquasar.com/wp-content/uploads/2023/08/PolarisSBPoolRFP47QTCB22R0001Amend0003.pdf)). Section G.12 notes task order evaluations typically reside in CPARS (same source). **[UNCERTAIN: GSA-hosted copy not retrieved; the PDF is a third-party mirror]**

3. **GSA Services MAC (draft Sections L and M, small business).** Offerors submit up to five Qualifying Projects per domain. For past performance, CPARS must be submitted when it exists, and the final rating is used (or the most current interim). Only five CPARS criteria are scored (quality, schedule, cost control, management, small business subcontracting), and each Relevant project rated Positive earns one credit out of five ([draft L&M](https://buy.gsa.gov/interact/system/files/Services%20MAC%20DRAFT%20L%26M%20-%20Small%20Business%20%282%29.pdf)). This is a draft, so final terms may differ.

4. **Air Force SBEAS, RFP FA8771-17-R-1000 (issued Sept 28, 2017).** Three past performance subfactors, each rated on relevance and quality and rolled into a confidence rating; satisfactory confidence on every subfactor was required, and neutral counted as below satisfactory ([GAO B-415716.22](https://www.gao.gov/assets/b-415716.22.pdf)). The solicitation itself was not retrieved; this is from the GAO decision.

5. **NNSA Pantex/Y-12 management and operating contract, PPQ attachment.** Offeror-initiated, government-collected PPQ with 15 rating areas; due date January 4, 2021 ([NNSA PPQ](https://www.energy.gov/sites/default/files/2020/11/f80/Sec%20L%20Attachment%20F%20-%20Past%20Performance%20Questionnaire%20%28PPQ%29.pdf)). Solicitation number is 89233220RNA000002 per the search listing titles **[UNCERTAIN: number not in the fetched excerpt]**.

**Status note.** NIH CIO-SP4 is no longer a live example. NITAAC filed its cancellation on Jan. 30, 2026, and plans to extend CIO-SP3 to April 29, 2027 ([Nextgov](https://www.nextgov.com/modernization/2026/02/nitaac-finally-pulls-plug-cio-sp4/411120/)).

## 5. CPARS

**Regulatory status (what is current).**
- The RFO moved contractor performance information to **Subpart 42.11** (42.1100 to 42.1104) ([RFO Part 42](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)). Old references to FAR 42.15 / 42.1503 map there. A GSA deviation memo confirms the renumbering (for example "formerly 42.1503(b)") ([GSA RFO Deviation Part 42 Supp. 1](https://www.acquisition.gov/sites/default/files/page_file_uploads/GSA_RFO_Deviation_Part-42_Supplement_1.pdf)).
- Past performance evaluation rules moved within Part 15: the RFO places them in 15.104, 15.202 and 15.301-1 rather than 15.305 (which now covers estimating system reviews) ([RFO Part 15](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15)). Old citations to "FAR 15.305(a)(2)" should be treated as legacy.
- The Part 42 text I retrieved is the RFO version; I could not confirm whether Part 42 is among the proposed-rule batches. **[UNCERTAIN]**

**Who writes evaluations.** Agencies prepare them, drawing on contracting, technical and program offices and sometimes end users (42.1103(a)). CPARS roles are Assessing Official Representative (enters proposed ratings), Assessing Official (validates, signs, sends to the contractor), Reviewing Official (handles disputes), and Contractor Representative ([RFO Part 42](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42); [CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)).

**What gets evaluated.** Required above the simplified acquisition threshold, and for construction at $900,000 or more and architect-engineer at $45,000 or more ([RFO Part 42, 42.1102](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)). Evaluations are due at least annually and at completion.

**Evaluation areas and scale.** Quality, Schedule, Cost Control, Management, Small Business, Regulatory, and up to three user-defined "Other" areas. Ratings are N/A, Unsatisfactory, Marginal, Satisfactory, Very Good, Exceptional ([CPARS Evaluation Data Dictionary](https://www.cpars.gov/cparsweb/assets/documents/CPARS-EvaluationDataDictionary.pdf)).

**Timelines.**
- Contractor has up to 14 calendar days from notification to comment, and disagreements go to a level above the contracting officer ([RFO Part 42, 42.1103](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)).
- Source selection officials can view the evaluation, with any contractor response, within 14 days after notification ([same](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)).
- The CPARS manual describes a 60-day comment window from the assessing official's signature, with the evaluation visible to source selection from day 15 regardless and the contractor locked out of commenting at day 61. It also lists contract registration within 30 days of award and an evaluation due date of period-of-performance end plus 120 days ([CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)). The 14-day and 60-day figures are different things (visibility versus comment window) as I read them; **[UNCERTAIN: confirm in the manual's workflow chapter]**.
- Agencies use CPARS information within 3 years of completion (6 for construction and A-E) ([RFO Part 42, 42.1102(f)](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)).

**Contractor access.** A contract's Focal Point assigns contractor access under Manage CPARS Access. The user gets an email, signs in at cpars.gov via Login.gov, and accepts the Rules of Behavior annually. Senior Contractor Representatives control access by Unique Entity ID and can view their organization's evaluations for source selection ([CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)). Evaluations for classified contracts and special access programs are not reported in CPARS ([RFO Part 42](https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42)).

**How source selection officials retrieve them.** Authorized users run Assessment Reports filtered by vendor name or UEI, exportable as HTML, XML or PDF ([CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)). PPIRS was retired in January 2019 with its data merged into CPARS, and the FAR names CPARS the official source ([Federal Register](https://www.govinfo.gov/content/pkg/FR-2019-09-10/html/2019-19362.htm)). The RFO text repeats that CPARS is the official source (42.1101(b)).

**Data flows and integrations.**
- Data dictionary fields include UEI, CAGE, NAICS, PSC, contract and order numbers, dates, value, contracting office and officer, and key subcontractors ([Data Dictionary](https://www.cpars.gov/cparsweb/assets/documents/CPARS-EvaluationDataDictionary.pdf)).
- FPDS is the contract-record side: the CPARS compliance report compares contracts in FPDS against completed evaluations ([CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)). How contracts are registered into CPARS from FPDS is not described in the pages I read. **[UNCERTAIN]**
- SAM: integrity records (formerly FAPIIS in CPARS) are now reported in SAM, and integrity-record capabilities move from CPARS to SAM.gov on November 17, 2026 ([GSA RFO Deviation Part 42 Supp. 1](https://www.acquisition.gov/sites/default/files/page_file_uploads/GSA_RFO_Deviation_Part-42_Supplement_1.pdf)). I did not verify that this transition occurred.
- **Contractor export/API: not found.** The manual describes Excel export of displayed data and report exports (HTML, XML, PDF) for authorized users, and mentions no API ([CPARS User Manual](https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf)). The practical path is a user-uploaded PDF or manual export. **[UNCERTAIN: absence in a fetched excerpt is not proof of absence]**
- Evaluations on contracts awarded before April 1, 2026 were to be marked Source Selection Information; the memo sets April 1, 2026 as the end of that marking ([GSA deviation memo](https://www.acquisition.gov/sites/default/files/page_file_uploads/GSA_RFO_Deviation_Part-42_Supplement_1.pdf)). Treat CPARS content as sensitive.

## 6. Data flow diagram

```mermaid
flowchart LR
  SAM["SAM.gov / agency portals<br/>(RFP, Sections L & M, amendments, Q&A)"] --> PT["Contractor proposal team<br/>(capture / proposal manager)"]
  PT <--> REC["Internal records<br/>SharePoint, status reports,<br/>CPARS PDFs, prior proposals"]
  PT <--> PM["Program managers / PIs<br/>(facts, metrics, customer contacts)"]
  PM <--> REC
  PT -. "request PPQ / verification form" .-> REF["Customer references<br/>(CO, COR)"]
  REF -. "PPQ direct to agency<br/>or signed form to offeror" .-> PT
  PT --> SUB["Submission<br/>(email, eBuy, portal, SAM)"]
  SUB --> EVAL["Agency evaluators<br/>(source selection board)"]
  CPARS["CPARS<br/>(official source, PPIRS merged)"] --> EVAL
  FPDS["FPDS / USAspending<br/>(contract records)"] -. "contract registration<br/>[UNCERTAIN mechanism]" .-> CPARS
  PT -. "manual login / export / PDF<br/>(no public API found)" .-> CPARS
  EVAL --> AWARD["Award / debrief / protest"]
  AWARD -. "new contract performance" .-> REC
  AGENCY["Agency CO / COR"] --> CPARS
  CPARS -. "notify, 14-day comment window" .-> PT
```

## 7. Competitive landscape

| Product | What it does | Overlap with our concept | Gap (from public pages) |
|---|---|---|---|
| [GovDash](https://www.govdash.com/govdash-versus-other-govcon-software) | End-to-end capture and proposal: sentence-level compliance matrix, drafts grounded in company past performance, contracts importable from USAspending by name/UEI, SharePoint/Drive/GovWin integrations | Closest. Links past performance to contract records and drafts from them. A sample query matched past performance to a section ([GovDash](https://www.govdash.com/features/proposal-cloud/past-performance)) | Pages do not say whether it imports CPARS, scores relevance against Section M, or checks verification and recency rules per solicitation. Ask for a demo. |
| [Deltek GovWin IQ](https://www.deltek.com/why-deltek/govwin-iq-vs-the-alternatives/) | Market intelligence: forecasts up to five years out, incumbent and recompete data, award history | Finds opportunities and competitor history | Page describes no past performance volume feature; the proposal items listed are not detailed. Focuses on the other side of the market. |
| [GovTribe](https://govtribe.com/features/capture-management) / [Unanet GovConCRM](https://unanet.com/crm-for-government-contracting/proposals) | Opportunity search, pipelines, awards research (GovTribe); CRM with repository for past performance, templates, resume generation and a separate ProposalAI product (Unanet) | Repository and reuse of past performance; Unanet connects project and ERP data | Reuse is template based per the page. Unanet's "70% faster" claim is the vendor's own. GovTribe's past performance AI feature is not confirmed in the pages I could read. |
| [Loopio](https://loopio.com/info/rfi-software) / Responsive | General RFP response automation: content library, AI first drafts, flags stale content | Library plus AI drafting model, good analogy for our retrieval design | No government or federal specifics on the page; no Section L/M or CPARS logic. |
| [GrantForward](https://doresearch.stanford.edu/stanford-research-development-office/finding-funding/funding-search-resources/grantforward) | Academic funding search: matches opportunities to a researcher profile built from publications and CV, saved-search alerts, 20,000+ sponsors | Opportunity-to-profile matching idea | Grants, not contracts. No proposal assembly, no performance record concept. |

## 8. Implications for the prototype

1. **Model each solicitation's rules as data.** Reference count, recency window, value floor, forms required, scoring method (points, confidence rating, credits) and subcontractor rules all differ (Section 4). Extract them from Section L/M into a checklist, with human confirmation.
2. **Build the contractor's evidence library first.** Contract number, customer, value, dates, scope, NAICS/PSC, key personnel, metrics, and CPARS ratings, with source documents attached. USAspending import by UEI is a feasible seed, as GovDash shows.
3. **Treat CPARS as a document ingestion problem.** With no public contractor API found, accept uploaded CPARS PDFs/exports, parse the evaluation areas and narratives, and keep the data in the user's tenant because evaluation content may be restricted.
4. **Rank candidate references against the RFP.** Score relevance (scope, size, complexity, NAICS/PSC), recency and CPARS quality, then show why a project was chosen. Flag a ceiling case like neutral-below-satisfactory.
5. **Generate narratives that avoid keyword echoing.** The SBEAS decision shows that thin narratives lose. Drafts should pull concrete facts and cite the source record, and flag missing facts rather than inventing them.
6. **Run a pre-submission compliance check.** Catch missing signatures or forms, stale projects, duplicate use across proposals, and unsubstantiated claims, which cost points in the examples above.
7. **Track the PPQ and verification workflow.** Generate request emails and forms, track which reference has responded, and handle the two return models (to the offeror versus direct to the agency).
8. **Design for regulatory churn.** Cite RFO locations (15.104, 15.202, 42.11) and pin the rules to the solicitation text so a rule change does not break outputs. Never auto-submit; the human owns the final volume.

## 9. Sources

Regulation and agency
- RFO Part 15 guide: https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-15
- RFO Part 42 guide: https://acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-42
- RFO model deviation text announcement (Sept 30, 2025): https://www.acquisition.gov/node/63942
- GSA RFO Deviation Part 42 Supplement 1: https://www.acquisition.gov/sites/default/files/page_file_uploads/GSA_RFO_Deviation_Part-42_Supplement_1.pdf
- FAR Subpart 5.2 (FAC 2026-01): https://www.acquisition.gov/far/subpart-5.2
- Nixon Peabody on second-round proposed rules (Sept 2026): https://www.nixonpeabody.com/-/media/files/alerts/2026/09/far_council_releases_second_round_of_far_overhaul_proposed_rules.pdf
- Federal Register 2019-19362 (PPIRS merged into CPARS): https://www.govinfo.gov/content/pkg/FR-2019-09-10/html/2019-19362.htm
- SAM.gov Get Opportunities API: https://open.gsa.gov/api/get-opportunities-public-api/

CPARS
- CPARS User Manual: https://www.cpars.gov/cparsweb/assets/documents/CPARS_User_Manual.pdf
- CPARS Evaluation Data Dictionary: https://www.cpars.gov/cparsweb/assets/documents/CPARS-EvaluationDataDictionary.pdf

Solicitations and decisions
- OASIS+ final RFP cover letter: https://buy.gsa.gov/interact/system/files/OASIS_Plus_Final%20RFP_CoverLetter.pdf
- OASIS+ sellers guide: https://www.gsa.gov/buy-through-us/products-and-services/professional-services/buy-professional-services/oasis-plus/sellers-guide/do-i-qualify-to-be-an-oasis-vendor
- Polaris SB Pool RFP 47QTCB22R0001 (mirror): https://iquasar.com/wp-content/uploads/2023/08/PolarisSBPoolRFP47QTCB22R0001Amend0003.pdf
- Services MAC draft L&M: https://buy.gsa.gov/interact/system/files/Services%20MAC%20DRAFT%20L%26M%20-%20Small%20Business%20%282%29.pdf
- GAO B-415716.22 (SBEAS): https://www.gao.gov/assets/b-415716.22.pdf
- NNSA Pantex/Y-12 PPQ: https://www.energy.gov/sites/default/files/2020/11/f80/Sec%20L%20Attachment%20F%20-%20Past%20Performance%20Questionnaire%20%28PPQ%29.pdf
- Nextgov on CIO-SP4 cancellation: https://www.nextgov.com/modernization/2026/02/nitaac-finally-pulls-plug-cio-sp4/411120/

Products
- GovDash: https://www.govdash.com/govdash-versus-other-govcon-software and https://www.govdash.com/features/proposal-cloud/past-performance
- Deltek GovWin IQ: https://www.deltek.com/why-deltek/govwin-iq-vs-the-alternatives/
- GovTribe: https://govtribe.com/features/capture-management
- Unanet GovConCRM proposals: https://unanet.com/crm-for-government-contracting/proposals
- Loopio: https://loopio.com/info/rfi-software
- GrantForward (Stanford): https://doresearch.stanford.edu/stanford-research-development-office/finding-funding/funding-search-resources/grantforward

## Open items for the team
- Read the full Section L/M of one live solicitation on SAM.gov in a browser (SAM pages would not render for my tools).
- Confirm CPARS timing (14-day versus 60-day) and FPDS-to-CPARS registration in the manual.
- Check whether Part 42 appears in a proposed-rule batch and whether the November 17, 2026 integrity-record move happened.
- Interview 2-3 proposal managers for effort and timeline estimates.
- Request GovDash and GovTribe demos to test CPARS import and relevance scoring.


## Addendum: real solicitation used in the prototype

**U.S. House of Representatives, OAM25035S, House Technology Alliance Program (H-TAP)**, Amendment 0004 (10/30/2025; offers
due November 28, 2025). Tier 1–3 end-user technology support for about 16,000 House staff and about 950 district offices.

Section L (Tab 6) asks for three current or recent (within three years) customer references of similar scope and size,
preferably public sector. Each reference lists:
- agency name and address;
- client contact's name, title and phone;
- number of clients served;
- description of deliverables;
- annual dollar value;
- performance periods;
- contract type.

Section M lists past performance as one of five phase-1 factors on a best-value basis.

A verbatim excerpt is in `data/rfps/HOUSE-OAM25035S.md`. Source:
https://www.house.gov/sites/default/files/2025-10/OAM25035S%200004%20-%20House%20Technology%20Alliance%20Program%20%28H-TAP%29.pdf
