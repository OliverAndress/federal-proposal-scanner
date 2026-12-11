> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — March 2023

**Contract:** 75ORH0-19-C-0029, ORHP Data Center Consolidation and Cloud Migration
**Reporting period:** 2023-03-01 through 2023-03-31
**Prepared by:** Angela Moretti, Program Manager
**Submitted to:** Douglas Eberhardt, COR
**Overall status:** GREEN

## 1. Summary

All 138 workloads are running in Azure Government. Wave 4 (25 workloads) cut over on its rebaselined date of 2022-10-17 and its 90-day stabilization period ended in January. The Sacramento data center, the last of the three, was vacated on 03-10. Remaining work is handover of operations to the ORHP infrastructure operations team and contract closeout by 2023-05-31.

## 2. Program completion status

| Measure | Value |
|---|---|
| Workloads migrated | 138 of 138 |
| Data centers decommissioned | 3 of 3 (Kansas City 2021-08, Atlanta 2022-07, Sacramento 2023-03) |
| Wave 1 cutover | 2020-09-14 (on baseline) |
| Wave 2 cutover | 2021-04-19 (on baseline) |
| Wave 3 cutover | 2022-03-21 (baseline 2021-11-15) |
| Wave 4 cutover | 2022-10-17 (rebaselined; original baseline 2022-06-13) |
| Operations runbooks delivered | 31 of 34 |

## 3. Operations of migrated workloads

| Measure | Target | March 2023 |
|---|---|---|
| Availability of migrated workloads in Azure Government | ≥ 99.9% | 99.93% |
| Priority 1 incidents | n/a | 1 |
| Critical patches applied within 15 days | ≥ 95% | 98% |
| Backup job success | ≥ 99% | 99.6% |

The Priority 1 incident on 03-07 was a storage account access-policy error introduced during a handover rehearsal; service was restored in 28 minutes.

## 4. Accomplishments

- Completed physical decommissioning support at Sacramento; equipment disposition records delivered.
- Delivered three further operations runbooks; the final three are in Government review.
- Held four of six planned handover workshops with the ORHP infrastructure operations team.
- Delivered the final cost comparison: annual infrastructure operating cost is 19% lower than the three-data-center baseline.

## 5. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| R-27 | ORHP operations team has two vacancies at handover | Extra workshop sessions recorded for future hires | Open, low |

Issue I-14 (Wave 3 delay) and risk R-19 (Wave 4 rebaseline) were closed in 2022.

## 6. Planned for next month

- Final two handover workshops.
- Transfer of monitoring and patching responsibility to the ORHP on 04-17.
- Draft final report and lessons learned.
