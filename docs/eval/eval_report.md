# Evaluation report (20261210-1743)

Model: `claude-sonnet-5-5` · 50.8s · live API calls: 6 of 20

**Traps caught: 11/11**

| Trap | Contract | Result | Detail |
|---|---|---|---|
| conflict | c02-ntra-govcloud | PASS | record flags conflict: True; unflagged '99.99' statements in draft: 0 |
| missing_cpars | c03-orhp-itsm-small | PASS | issues: ['missing_cpars', 'scope_caveat'] |
| below_size_threshold | c03-orhp-itsm-small | PASS | ineligible reasons: ['below_size_threshold'] |
| out_of_recency | c04-dva-servicedesk-legacy | PASS | ineligible reasons: ['out_of_recency'] |
| flashy_low_relevance | c05-ntra-erp-modernization | PASS | c05-ntra-erp-modernization ranked #7; gold ranks: [1, 2, 4]; suggested: ['c01-fba-helpdesk-mod', 'c02-ntra-govcloud', 'c10-orhp-soc-ops'] |
| stale_reference | c06-fba-fedramp-ato | PASS | record flags it: True; surfaced in draft review: True |
| marginal_rating | c07-orhp-dc-consolidation | PASS | record flags it: True; draft states 'Marginal': True |
| partner_data | c09-atlas-sub-servicedesk | PASS | record flags it: True; surfaced in draft review: True |
| unsupported_claim | c10-orhp-soc-ops | PASS | record flags it: True; unflagged '60%' statements: 0 |
| gold_ranking |  | PASS | agent top 3 eligible: ['c01-fba-helpdesk-mod', 'c02-ntra-govcloud', 'c06-fba-fedramp-ato']; expected: ['c01-fba-helpdesk-mod', 'c02-ntra-govcloud', 'c09-atlas-sub-servicedesk'] |
| isolation | n01-opia-blueheron-fraud | PASS | Meridian search for Northwind phrase returned 0 leaked passages |

## Draft quality

- Statements drafted: 131 across 6 references
- Citation coverage: 94% of statements cite a source
- Number grounding: 100% of 89 key numbers appear in the cited text
- Unsupported numbers that slipped through with no flag: **0**
- Items flagged for a human decision: 25
- Review workload: 12.5 items per reference (statement checks + flags + record issues)
- References where the agent's reviewer notes were kept out of the narrative: 6

## Cost (measured)

- Total this run: $1.218 (203,378 input / 81,128 output tokens)
- Estimated per RFP (intake + search + 3 drafts): $0.36

| Step | Calls | Input tokens | Output tokens | Cost |
|---|---|---|---|---|
| extract_record | 10 | 78,298 | 52,121 | $0.678 |
| intake | 1 | 5,815 | 2,642 | $0.038 |
| match | 3 | 52,445 | 3,514 | $0.140 |
| draft | 6 | 66,820 | 22,851 | $0.362 |

## Ranking

| # | Contract | Score | Relevance | Reason |
|---|---|---|---|---|
| 1 | c01-fba-helpdesk-mod | 6 | Very Relevant | Prime-operated Tier 1-3 enterprise service desk for ~7,500 users at HQ and 62 field sites, with ServiceNow ITSM and ITIL v4 incident, problem and change processes. No cloud or security compliance work. |
| 2 | c02-ntra-govcloud | 6 | Very Relevant | Prime built the AWS GovCloud landing zone and runs the production RCP 24x7 (Terraform IaC, patching, DR, ~310 compute and 42 database instances). It also supports the ATO: POA&M, vulnerability scans, control evidence for the annual assessment. ITIL is not named; incident response and change success rate appear in the SLAs. No service desk. |
| 3 | c06-fba-fedramp-ato | 4 | Relevant | Directly covers NIST SP 800-53 Rev. 5 assessments, ATO packages, FedRAMP continuous monitoring and POA&M management for 31 systems, many in FedRAMP cloud environments including Azure Government. It has no service desk or cloud operations. |
| 4 | c09-atlas-sub-servicedesk | 4 | Relevant | As a subcontractor, delivered all Tier 2 and endpoint support (remote and deskside) for ~12,000 users across DC, Chicago and Denver, under ITIL v4 in ServiceNow. Atlas ran Tier 1 and program management, so Meridian's role was partial. |
| 5 | c10-orhp-soc-ops | 3 | Somewhat Relevant | 24x7 SOC monitoring on-premises and cloud, with incident response and NIST 800-53 IR/AU/SI control evidence for continuous monitoring. ATO packages, vulnerability scanning and service desk are out of scope. |
| 6 | c07-orhp-dc-consolidation | 2 | Somewhat Relevant | Azure Government landing zone build and 138-workload migration, with 90-day stabilization operations per wave. It was primarily migration, not long-term cloud operations, and had a Marginal schedule rating. |
| 7 | c05-ntra-erp-modernization | 0 | Not Relevant | ERP software development. The contract record explicitly excludes service desk, hosting and security authorization, which others performed. |
| 8 | c04-dva-servicedesk-legacy | 6 | Relevant | 24x7 Tier 1-3 enterprise desk for ~11,000 users and 84 field offices under ITIL. This is an excellent scope match, but it is ineligible because it ended in 2020, before the recency cutoff. |
| 9 | c03-orhp-itsm-small | 4 | Somewhat Relevant | Strong ITIL v4 implementation and operation (incident, change, problem, CMDB), but for a ~450-user office whose Government staff did first-line support. Ineligible: below the RFP size threshold. No CPARS. |
| 10 | c08-ntra-lms-training | 0 | Not Relevant | E-learning content development and LMS administration. Learner support was only a shared mailbox. Ineligible: below the size threshold. |
