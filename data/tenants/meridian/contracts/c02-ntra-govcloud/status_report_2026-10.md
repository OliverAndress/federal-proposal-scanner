> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — October 2026

**Contract:** 69NTR0-22-C-0019, NTRA Records Cloud Platform (RCP) Migration and Operations
**Reporting period:** 2026-10-01 through 2026-10-31
**Prepared by:** Calvin Oyelaran, Program Manager
**Submitted to:** Anthony Delacroix, COR
**Overall status:** GREEN

## 1. Summary

All service levels were met in the eighth month of Option Year 4. The RCP continues to host 46 applications in AWS GovCloud. The NTRA has indicated it intends to recompete this requirement; Meridian delivered a draft transition-out plan on 10-15 as required by the contract.

## 2. Service level performance

| Measure | Requirement | October 2026 | Status |
|---|---|---|---|
| RCP production platform availability (month) | ≥ 99.9% | 99.95% | Met |
| RCP production platform availability (rolling 12 months) | ≥ 99.9% | 99.95% | Met |
| Priority 1 incidents | n/a | 1 | — |
| Priority 1 response within 15 minutes | 100% | 100% | Met |
| Change success rate | ≥ 97% | 99.4% | Met |
| Critical patches applied within 15 days | ≥ 98% | 99.3% | Met |
| Backup job success | ≥ 99% | 99.9% | Met |

Platform availability of 99.95% for October reflects approximately 22 minutes of unplanned downtime on 10-08, when an expired internal certificate interrupted the carrier registry's authentication path. Certificate expiry monitoring has been extended to cover internal certificate authorities. Availability continues to be measured by the Government-approved synthetic monitoring service, excluding approved maintenance windows.

## 3. Security compliance

| Measure | October 2026 |
|---|---|
| Monthly vulnerability scans delivered on time | Yes |
| Open POA&M items (RCP) | 6 |
| POA&M items closed in month | 2 |
| POA&M items past due | 0 |

Continuous monitoring evidence for the first quarter of the fiscal year is on schedule for delivery in November.

## 4. Cost management

Monthly cloud spend was 2.6% under the approved budget.

## 5. Accomplishments

- Delivered the draft transition-out plan.
- Completed the semiannual disaster recovery exercise with all recovery objectives met.
- Closed risk R-17 after two consecutive failover tests met the design target.

## 6. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| R-21 | Recompete may cause staff uncertainty in the final months | Retention plan in place for key personnel | Open, low |

## 7. Planned for next month

- Quarterly continuous monitoring evidence package.
- Annual review of reserved-capacity commitments.
