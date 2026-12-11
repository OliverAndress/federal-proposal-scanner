> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# CONTRACTOR PERFORMANCE ASSESSMENT REPORT (CPAR)

*Source Selection Information — see FAR 2.101, 3.104 and 42.1503*

| Field | Value |
|---|---|
| Contractor | Meridian Federal Solutions, Inc., Reston, VA |
| Contract Number | 75ORH0-19-C-0029 |
| Agency | Office of Rural Health Programs (ORHP) |
| Contract Type | Firm-Fixed-Price / Time-and-Materials |
| Contract Value | $11,200,000 |
| Period of Performance | 2019-06-01 to 2023-05-31 |
| Period of Assessment | 2021-06-01 to 2022-05-31 |
| Report Type | Interim |
| NAICS | 541512 |
| Requirement Description | Consolidation of three agency data centers through migration of 138 workloads to Microsoft Azure Government |

## Evaluation Areas

| Evaluation Area | Past Rating | Current Rating |
|---|---|---|
| Quality | Very Good | Very Good |
| Schedule | Satisfactory | Marginal |
| Cost Control | Satisfactory | Satisfactory |
| Management | Very Good | Satisfactory |
| Small Business Subcontracting | Satisfactory | Satisfactory |
| Regulatory Compliance | Very Good | Very Good |

## Assessing Official Narratives

**Quality — Very Good.** Workloads migrated by the contractor have performed well in Azure Government. Availability of migrated workloads exceeded 99.9 percent throughout the period, and no workload had to be rolled back after cutover. The landing zone design has needed no significant rework. When Wave 3 did cut over, it did so cleanly.

**Schedule — Marginal.** The Wave 3 migration, comprising 44 workloads, slipped four months, from its baseline cutover date of 2021-11-15 to 2022-03-21. The principal cause was the contractor's failure during discovery to identify a dependency of 11 workloads on a legacy licensing server, which was found only in pre-cutover testing and required seven weeks of redesign. The Government acknowledges that late delivery of a Government-furnished network circuit and the annual grant-award change freeze contributed to the length of the delay, but the delay would not have begun without the discovery error. The slip forced a rebaseline of Wave 4 and delayed closure of the Atlanta data center, at a cost to the Government in extended facility charges. The contractor's corrective actions were sound and it met the revised date, which is why the rating is not lower.

**Cost Control — Satisfactory.** The firm-fixed-price structure protected the Government from the contractor's rework costs, and the contractor added a migration engineer at its own expense. Time-and-Materials stabilization hours were within ceiling.

**Management — Satisfactory.** Reporting of the Wave 3 problem was honest once the dependency was found, but the Government first learned of the likely slip three weeks after the contractor's team did. The contractor replaced its Program Manager in April 2022; communication has since improved.

**Small Business Subcontracting — Satisfactory.** Subcontracting plan goals were met.

**Regulatory Compliance — Very Good.** The landing zone was built to the agency's security baseline, and the contractor's evidence supported the Azure Government environment's authorization without findings against contractor-implemented controls.

## Recommendation

Given what I know today about the contractor's ability to perform in accordance with this contract's most significant requirements, I would recommend them for similar requirements in the future, provided that discovery and dependency validation receive close Government oversight.

## Assessing Official

Douglas Eberhardt, Contracting Officer's Representative, Infrastructure Operations Division, ORHP
douglas.eberhardt@orhp.example.gov, 816-555-0148
Date signed: 2022-07-14

## Contractor Representative Comments

Meridian does not concur with the Schedule rating and respectfully requests that it be reconsidered as Satisfactory. We accept responsibility for the missed dependency and have said so since October 2021. However, of the four months of delay, ten weeks ran concurrently with the late Government-furnished circuit, without which the Atlanta workloads could not have cut over on the baseline date in any event, and a further four weeks fell within the Government's change freeze. We added a second engineer at our own cost, re-ran discovery for every remaining workload, introduced a dependency validation gate, and met the revised date. We concur with all other ratings.

Angela Moretti, Program Manager — Date: 2022-07-26

## Reviewing Official

I have reviewed the evaluation and the contractor's comments. The Schedule rating of Marginal stands. The contractor's corrective actions are noted and are reflected in the narrative.

Harriet Oyelowo, Division Director, Infrastructure Operations Division, ORHP — Date: 2022-08-09
