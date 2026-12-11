> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — June 2025

**Contract:** 69NTR0-22-C-0019, NTRA Records Cloud Platform (RCP) Migration and Operations
**Reporting period:** 2025-06-01 through 2025-06-30
**Prepared by:** Calvin Oyelaran, Program Manager
**Submitted to:** Anthony Delacroix, COR
**Overall status:** GREEN

## 1. Summary

All service levels were met. The RCP continues to host 46 applications in AWS GovCloud. The runtime upgrade for the two refactored applications (risk R-12) was completed last fiscal year and the risk remains closed. The team supported the NTRA's annual security assessment, which concluded on 06-20 with no high-severity findings against controls Meridian operates.

## 2. Service level performance

| Measure | Requirement | June 2025 | Status |
|---|---|---|---|
| RCP production platform availability (month) | ≥ 99.9% | 99.95% | Met |
| RCP production platform availability (rolling 12 months) | ≥ 99.9% | 99.95% | Met |
| Priority 1 incidents | n/a | 1 | — |
| Priority 1 response within 15 minutes | 100% | 100% | Met |
| Change success rate | ≥ 97% | 99.2% | Met |
| Critical patches applied within 15 days | ≥ 98% | 99.1% | Met |
| Backup job success | ≥ 99% | 99.9% | Met |

Platform availability of 99.95% for June reflects approximately 22 minutes of unplanned downtime on 06-17 caused by a managed database failover that took longer than designed. A connection-pool setting was corrected under an emergency change. The measurement method is unchanged: Government-approved synthetic monitoring, excluding approved maintenance windows.

## 3. Security compliance

| Measure | June 2025 |
|---|---|
| Monthly vulnerability scans delivered on time | Yes |
| Open POA&M items (RCP) | 9 |
| POA&M items closed in month | 3 |
| POA&M items past due | 0 |

## 4. Cost management

Monthly cloud spend was 4.0% under the approved budget, helped by the reserved-capacity commitments renewed in April.

## 5. Accomplishments

- Completed the semiannual disaster recovery exercise with all recovery objectives met.
- Migrated pipeline runners to hardened images.
- Delivered updated system architecture diagrams for the ATO package.

## 6. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| R-17 | Database failover duration exceeds design target under peak load | Connection-pool fix applied; load test scheduled for July | Open, medium |

## 7. Planned for next month

- Failover load test.
- Quarterly access review and cost optimization briefing.
