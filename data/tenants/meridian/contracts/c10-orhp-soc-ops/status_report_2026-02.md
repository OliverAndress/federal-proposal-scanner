> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — February 2026

**Contract:** 75ORH0-23-C-0015, ORHP Security Operations Center Monitoring and Incident Response Services
**Reporting period:** 2026-02-01 through 2026-02-28
**Prepared by:** Isabel Fontaine, SOC Program Manager
**Submitted to:** Nathaniel Brooks, COR
**Overall status:** GREEN

## 1. Summary

February was the first month of Option Year 3. All service levels were met. One incident, unauthorized use of a contractor account belonging to another ORHP vendor, met the threshold for external reporting and was reported within the required timeframe. The SIEM ingestion risk raised last year was closed after the Government approved the log-filtering proposal.

## 2. Service level performance

| Measure | Requirement | February 2026 | Status |
|---|---|---|---|
| Security events ingested | n/a | 2.3 billion | — |
| Alerts triaged | n/a | 15,210 | — |
| High-severity alerts triaged within 15 minutes | ≥ 97% | 98.7% | Met |
| Incidents escalated to the Government | n/a | 33 | — |
| Mean time to respond, high-severity incidents | ≤ 60 min | 39 min | Met |
| Reportable incidents reported within required timeframe | 100% | 1 of 1 (100%) | Met |
| User-reported phishing messages processed | n/a | 2,040 | — |
| Phishing reports dispositioned within 4 hours | ≥ 95% | 97.9% | Met |

Mean time to respond is measured from alert assignment to the start of containment action, as defined in the Performance Requirements Summary.

## 3. Reportable incident

On 02-11 the SOC identified logins to a vendor's ORHP account from an unexpected location. The account was disabled 31 minutes after alert assignment. Investigation found that the vendor employee's credentials had been reused from a breached personal account. No ORHP data was accessed beyond the vendor's own project workspace. The initial report was filed within one hour and the final report on 02-20.

## 4. Accomplishments

- Completed the reportable-incident response and after-action review.
- Tuned 17 correlation rules and deployed 4 new detections.
- Delivered the monthly threat briefing.
- Supported the annual assessment of the incident response control family; assessors recorded no findings against SOC-operated controls.

## 5. Staffing

16 of 16 positions filled.

## 6. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| R-14 | SIEM ingestion ceiling | Log filtering approved and implemented | Closed |
| R-16 | Third-party account hygiene (root cause of the 02-11 incident) | Recommendation for mandatory phishing-resistant authentication for vendor accounts delivered to the CISO | Open, medium |

## 7. Financial status

Firm-fixed-price invoice submitted on schedule.

## 8. Planned for next month

- Quarterly tabletop exercise (cloud account compromise scenario).
- Annual review of the incident response plan and playbooks.
