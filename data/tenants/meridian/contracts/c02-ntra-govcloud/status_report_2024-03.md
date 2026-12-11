> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — March 2024

**Contract:** 69NTR0-22-C-0019, NTRA Records Cloud Platform (RCP) Migration and Operations
**Reporting period:** 2024-03-01 through 2024-03-31
**Prepared by:** Calvin Oyelaran, Program Manager
**Submitted to:** Anthony Delacroix, COR
**Overall status:** GREEN

## 1. Summary

March was the third full month of steady-state operations following completion of the final migration wave in December 2023. All 46 applications are running on the RCP in AWS GovCloud. All service levels were met. Decommissioning of the second legacy data center, a Government-led activity, completed on 03-22.

## 2. Service level performance

| Measure | Requirement | March 2024 | Status |
|---|---|---|---|
| RCP production platform availability (month) | ≥ 99.9% | 99.95% | Met |
| RCP production platform availability (since go-live) | ≥ 99.9% | 99.95% | Met |
| Priority 1 incidents | n/a | 1 | — |
| Priority 1 response within 15 minutes | 100% | 100% | Met |
| Change success rate | ≥ 97% | 98.9% | Met |
| Critical patches applied within 15 days | ≥ 98% | 98.7% | Met |
| Backup job success | ≥ 99% | 99.8% | Met |

The RCP production platform availability of 99.95% for the month reflects approximately 22 minutes of unplanned downtime on 03-13, when a misconfigured load balancer health check removed healthy targets from the records request system. The root cause was corrected the same day and a pipeline check was added to prevent recurrence. Availability is measured by the Government-approved synthetic monitoring service and excludes approved maintenance windows.

## 3. Security compliance

| Measure | March 2024 |
|---|---|
| Monthly vulnerability scans delivered on time | Yes |
| Open POA&M items (RCP) | 14 |
| POA&M items closed in month | 5 |
| POA&M items past due | 0 |

Control implementation evidence for the annual assessment was delivered to the NTRA Information System Security Officer on 03-08.

## 4. Cost management

Monthly cloud spend was 3.1% under the approved budget. Right-sizing of 18 development instances took effect on 03-04.

## 5. Accomplishments

- Completed the first post-migration disaster recovery exercise; recovery time objective met for all Tier 1 applications.
- Retired the temporary migration network links.
- Delivered the as-built architecture document.

## 6. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| R-12 | Two refactored applications depend on an end-of-support runtime | Upgrade planned for Q3 FY24 | Open, medium |

## 7. Planned for next month

- Quarterly access review.
- Reserved-capacity purchase recommendation.
