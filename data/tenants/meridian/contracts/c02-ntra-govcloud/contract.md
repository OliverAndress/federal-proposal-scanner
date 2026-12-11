> SYNTHETIC DATA — fictional company, people, agencies and contracts, created for coursework.

# Contract Record — NTRA GovCloud Migration and Operations

| Field | Value |
|---|---|
| Contract number | 69NTR0-22-C-0019 |
| Program title | Records Cloud Platform (RCP) Migration and Operations |
| Customer agency | National Transportation Records Agency (NTRA), Office of Information Technology |
| Contracting office | NTRA Acquisition Services Division, Washington, DC |
| Contract type | Firm-Fixed-Price (cloud operations) with Labor-Hour line items (migration and engineering projects) |
| Meridian role | Prime contractor |
| Total contract value | $9.4M (base plus four option years) |
| Annual value | Approximately $1.88M |
| Period of performance | Start 2022-03-01 — End 2027-02-28 |
| Status | Ongoing (Option Year 4 in progress) |
| Place of performance | NTRA headquarters, Washington, DC; Meridian cloud operations center, Reston, VA; remote |

## Scope of work

Meridian migrated the NTRA's application portfolio from two agency-operated data centers to AWS GovCloud (US) and now operates the resulting environment, the Records Cloud Platform (RCP). The RCP production platform hosts 46 applications, including the agency's public records request system and its vehicle and carrier registries. Migration of all 46 applications was completed in December 2023; the contract has been in steady-state operations since.

- Design and build of the AWS GovCloud landing zone (multi-account structure, network segmentation, identity federation)
- Migration of 46 applications in five waves, with rehost, replatform and refactor paths selected per application
- 24x7 monitoring and incident response for the RCP production platform
- Infrastructure as code (Terraform) and pipeline maintenance; operating system and middleware patching
- Backup, disaster recovery testing and capacity management
- Cloud cost management and monthly spend reporting
- Security compliance support: monthly vulnerability scanning, POA&M tracking, NIST SP 800-53 control implementation evidence, and inputs to the RCP Authorization to Operate (ATO) package, which builds on the cloud provider's FedRAMP High authorization

## Service level requirements

| Measure | Requirement |
|---|---|
| RCP production platform availability | 99.9% or greater per month |
| Priority 1 incident response | 15 minutes |
| Critical patches applied | 98% within 15 calendar days |
| Change success rate | 97% or greater |

## Environment size

Approximately 310 compute instances and 42 managed database instances across production, staging and development accounts.

## Key personnel

| Role | Name |
|---|---|
| Program Manager | Calvin Oyelaran |
| Cloud Operations Lead | Renee Thibodeaux |
| Lead Cloud Architect | Arjun Malhotra |
| Security Compliance Lead | Fiona Gallagher |

## Customer point of contact

| Field | Value |
|---|---|
| Name | Anthony Delacroix |
| Title | Contracting Officer's Representative, Cloud and Infrastructure Services Branch |
| Email | anthony.delacroix@ntra.example.gov |
| Phone | 202-555-0117 |
| Last confirmed | 2026-11-20 (monthly program review; Mr. Delacroix remains the COR) |

Contracting Officer: Joanna Steadman, joanna.steadman@ntra.example.gov, 202-555-0115.
