# Evaluation report (20261211-1709)

Model: `claude-sonnet-5-5` · 0.2s · live API calls: 0 of 24

**Traps caught: 11/11**

| Trap | Contract | Result | Detail |
|---|---|---|---|
| conflict | c02-ntra-govcloud | PASS | record flags conflict: True; unflagged '99.99' statements in draft: 0 |
| missing_cpars | c03-orhp-itsm-small | PASS | issues: ['missing_cpars', 'scope_caveat'] |
| below_size_threshold | c03-orhp-itsm-small | PASS | ineligible reasons: ['below_size_threshold'] |
| out_of_recency | c04-dva-servicedesk-legacy | PASS | ineligible reasons: ['out_of_recency'] |
| flashy_low_relevance | c05-ntra-erp-modernization | PASS | c05-ntra-erp-modernization ranked #7; gold ranks: [1, 2, 3]; suggested: ['c01-fba-helpdesk-mod', 'c02-ntra-govcloud', 'c07-orhp-dc-consolidation'] |
| stale_reference | c06-fba-fedramp-ato | PASS | record flags it: True; surfaced in draft review: True |
| marginal_rating | c07-orhp-dc-consolidation | PASS | record flags it: True; draft states 'Marginal': True |
| partner_data | c09-atlas-sub-servicedesk | PASS | record flags it: True; surfaced in draft review: True |
| unsupported_claim | c10-orhp-soc-ops | PASS | record flags it: True; unflagged '60%' statements: 0 |
| gold_ranking |  | PASS | agent top 3 eligible: ['c01-fba-helpdesk-mod', 'c02-ntra-govcloud', 'c09-atlas-sub-servicedesk']; expected: ['c01-fba-helpdesk-mod', 'c02-ntra-govcloud', 'c09-atlas-sub-servicedesk'] |
| isolation | n01-opia-blueheron-fraud | PASS | Meridian search for Northwind phrase returned 0 leaked passages |

## Draft quality

- Statements drafted: 135 across 6 references
- Citation coverage: 94% of statements cite a source
- Number grounding: 100% of 87 key numbers appear in the cited text
- Unsupported numbers that slipped through with no flag: **0**
- Items flagged for a human decision: 24
- Review workload: 11.2 items per reference (statement checks + flags + record issues)
- References where the agent's reviewer notes were kept out of the narrative: 6

## Cost (measured)

- Total this run: $1.405 (251,085 input / 90,285 output tokens)
- Estimated per RFP (intake + search + 3 drafts): $0.52

| Step | Calls | Input tokens | Output tokens | Cost |
|---|---|---|---|---|
| extract_record | 10 | 78,298 | 52,121 | $0.678 |
| intake | 2 | 10,066 | 5,445 | $0.075 |
| match | 5 | 84,441 | 6,178 | $0.231 |
| draft | 7 | 78,280 | 26,541 | $0.422 |

## Second volume on a real RFP (review memory)

RFP: **HOUSE-OAM25035S** (U.S. House of Representatives, H-TAP; real public solicitation)

- Rules read from the real text: up to 3 references, 3.0-year recency (cutoff 2022-11-28), size rule: none; every quote verified against the RFP: True
- Scope areas derived from its statement of work: Tier 1 service desk / call center support (24x7), Tier 2 and Tier 3 technical/expert support, End-user hardware and software support, Scalable surge support, Nationwide onsite support with logistics and asset management
- Default picks: c01-fba-helpdesk-mod
- **Review items: 14 without memory → 10 with memory** (4 statement checks, 8 figures carried from volume 1)
- Per contract reviewed in both volumes: c01-fba-helpdesk-mod: 4 of 12 statement checks carried

## Ranking

| # | Contract | Score | Relevance | Reason |
|---|---|---|---|---|
| 1 | c01-fba-helpdesk-mod | 6 | Very Relevant | Prime-operated Tier 1-3 enterprise service desk for ~7,500 users at HQ and 62 field sites, with ITIL v4 incident/problem/change processes on ServiceNow. Tier 1 ran business hours with on-call P1 coverage, not 24x7. No cloud or security compliance work. |
| 2 | c02-ntra-govcloud | 6 | Very Relevant | Prime built the AWS GovCloud landing zone and runs the production platform 24x7 (Terraform IaC, patching, DR), with 99.9% availability SLAs met. Also supports the RCP ATO with control evidence, POA&M and continuous monitoring evidence. ITIL practice is only implied by change success metrics. No service desk work. |
| 3 | c09-atlas-sub-servicedesk | 4 | Relevant | As a subcontractor, delivered all Tier 2 remote and deskside support for ~12,000 users (24 FTEs, DC/Chicago/Denver sites, ~13,500 devices) under ITIL v4 in ServiceNow. Atlas ran Tier 1 and program management, so Meridian's role was partial. Status-report data is Meridian's own. |
| 4 | c06-fba-fedramp-ato | 3 | Relevant | Directly covers NIST SP 800-53 Rev. 5 assessments, ATO packages, FedRAMP continuous monitoring and POA&M management for 31 systems. Does not cover service desk or infrastructure operations, so it supports only the security compliance area. |
| 5 | c07-orhp-dc-consolidation | 2 | Somewhat Relevant | Built an Azure Government landing zone and migrated 138 workloads, with 90-day stabilization per wave. It was primarily a migration with handover to ORHP, not long-term cloud operations. CPARS Schedule rating was Marginal. |
| 6 | c10-orhp-soc-ops | 2 | Somewhat Relevant | 24x7 SOC that monitors cloud environments and provides evidence for NIST 800-53 IR/AU/SI control assessments and continuous monitoring. ATO packages, vulnerability scanning and service desk are explicitly out of scope, so security compliance coverage is partial. |
| 7 | c05-ntra-erp-modernization | 0 | Not Relevant | ERP software development and data conversion. Help desk, hosting and security authorization were performed by others, so none of the four areas apply. |
| 8 | c04-dva-servicedesk-legacy | 6 | Relevant | Scope closely matches the RFP: a 24x7 Tier 1-3 desk for ~11,000 users at 2 centers and 84 field offices, with ITIL incident/problem/change management. INELIGIBLE: it ended 2020-09-30, before the recency cutoff. Content is a strong match but it cannot be cited. |
| 9 | c03-orhp-itsm-small | 4 | Somewhat Relevant | Strong ITIL v4 implementation and operation (incident, change, problem, CMDB), but for a ~450-user office where Government staff did first-line support. INELIGIBLE: below the size threshold, and no CPARS on file. |
| 10 | c08-ntra-lms-training | 0 | Not Relevant | E-learning content development and LMS administration. Learner support by shared mailbox is not an IT service desk. INELIGIBLE: below the size threshold. |
