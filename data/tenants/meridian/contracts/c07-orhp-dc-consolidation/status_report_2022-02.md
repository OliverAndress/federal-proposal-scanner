> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — February 2022

**Contract:** 75ORH0-19-C-0029, ORHP Data Center Consolidation and Cloud Migration
**Reporting period:** 2022-02-01 through 2022-02-28
**Prepared by:** Stuart Pennington, Program Manager
**Submitted to:** Douglas Eberhardt, COR
**Overall status:** RED (schedule)

## 1. Summary

Wave 3 remains behind its baseline. The baseline cutover date was 2021-11-15. The revised cutover date agreed with the Government is 2022-03-21, a delay of four months. Waves 1 and 2 (69 of 138 workloads) remain stable in Azure Government. Quality of the migrated workloads is not in question; the problem is schedule.

## 2. Migration progress

| Measure | Value |
|---|---|
| Workloads migrated to date | 69 of 138 (Waves 1 and 2) |
| Wave 3 workloads | 44 |
| Wave 3 workloads passed pre-cutover testing | 37 of 44 |
| Wave 3 baseline cutover | 2021-11-15 |
| Wave 3 revised cutover | 2022-03-21 |
| Wave 4 baseline cutover | 2022-06-13 (rebaseline proposal in preparation) |

## 3. Causes of the Wave 3 delay

1. **Undiscovered dependency.** In October 2021, pre-cutover testing showed that 11 Wave 3 workloads depended on a legacy licensing server in the Atlanta data center that Meridian's discovery had not recorded. Rework of the migration design for those workloads took seven weeks. This was a Meridian discovery error.
2. **Network circuit.** The Government-furnished dedicated circuit between the Atlanta site and Azure Government was delivered on 2022-01-24, ten weeks after its planned date.
3. **Change freeze.** The ORHP grant-award change freeze (mid-December to mid-January) closed the earliest recovery window.

## 4. Corrective actions

- Re-ran dependency discovery for all remaining workloads in Waves 3 and 4 using an additional agent-based tool; 6 further dependencies were found and documented.
- Added a dependency validation gate 60 days before each cutover.
- Assigned a second migration engineer to Wave 3 at Meridian's expense.

## 5. Operations of migrated workloads (stabilization and steady state)

| Measure | Target | February 2022 |
|---|---|---|
| Availability of migrated workloads in Azure Government | ≥ 99.9% | 99.92% |
| Priority 1 incidents | n/a | 0 |
| Critical patches applied within 15 days | ≥ 95% | 97% |

## 6. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| I-14 | Wave 3 cutover four months behind baseline | Revised date 2022-03-21; weekly checkpoint with COR | Open |
| R-19 | Wave 4 baseline no longer achievable | Rebaseline proposal due to the Contracting Officer 03-11 | Open, high |

## 7. Planned for next month

- Complete testing of the remaining 7 Wave 3 workloads.
- Wave 3 cutover on 03-21.
