> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Monthly Status Report — May 2025

**Contract:** 75ORH0-23-C-0015, ORHP Security Operations Center Monitoring and Incident Response Services
**Reporting period:** 2025-05-01 through 2025-05-31
**Prepared by:** Isabel Fontaine, SOC Program Manager
**Submitted to:** Nathaniel Brooks, COR
**Overall status:** GREEN

## 1. Summary

All service levels were met in the fourth month of Option Year 2. The SOC handled a credential-phishing campaign aimed at field-site staff in the second week of the month; 14 accounts were reset as a precaution and no compromise was confirmed. No incidents in the month met the threshold for external reporting.

## 2. Service level performance

| Measure | Requirement | May 2025 | Status |
|---|---|---|---|
| Security events ingested | n/a | 2.1 billion | — |
| Alerts triaged | n/a | 14,620 | — |
| High-severity alerts triaged within 15 minutes | ≥ 97% | 98.4% | Met |
| Incidents escalated to the Government | n/a | 38 | — |
| Mean time to respond, high-severity incidents | ≤ 60 min | 42 min | Met |
| Reportable incidents reported within required timeframe | 100% | n/a (none) | Met |
| User-reported phishing messages processed | n/a | 1,930 | — |
| Phishing reports dispositioned within 4 hours | ≥ 95% | 97.2% | Met |

Mean time to respond is measured from alert assignment to the start of containment action, as defined in the Performance Requirements Summary.

## 3. Accomplishments

- Contained the field-site credential-phishing campaign: sender infrastructure blocked within 35 minutes of the first user report; 212 delivered messages purged from mailboxes.
- Tuned 23 correlation rules, reducing duplicate alerts from the cloud identity log source.
- Deployed 6 new detections for token-theft techniques.
- Delivered the monthly threat briefing and the incident response evidence package for the annual control assessment.

## 4. Staffing

16 of 16 positions filled. All analysts current on required certifications.

## 5. Risks and issues

| ID | Description | Mitigation | Status |
|---|---|---|---|
| R-14 | SIEM license ingestion ceiling may be reached in Q4 as new cloud log sources are onboarded | Log-filtering proposal delivered to the COR 05-22 | Open, medium |

## 6. Financial status

Firm-fixed-price invoice submitted on schedule.

## 7. Planned for next month

- Quarterly tabletop exercise (ransomware scenario) with the ORHP incident response team.
- Onboard two additional Azure Government subscriptions as log sources.
