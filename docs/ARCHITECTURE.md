# Architecture

## Pipeline

```mermaid
flowchart LR
  subgraph Tenant["One customer's isolated workspace"]
    D[(Contract files<br/>contracts, status reports,<br/>CPARS, old proposals, notes)] --> X[Library check<br/>Claude: extract record]
    X --> V{{Code checks<br/>quotes exist? numbers agree?<br/>CPARS on file? recency?}}
    V --> R[(Contract records<br/>+ health + issues)]
    D --> I[(Search index<br/>BM25, per tenant)]
  end
  RFP[RFP from SAM.gov] --> IN[Intake<br/>Claude: rules + quotes]
  IN --> H1{{Human confirms checklist}}
  H1 --> M[Search & score agent<br/>tools: search_documents,<br/>get_contract_record, submit_ranking]
  I --> M
  R --> M
  M --> E{{Code: eligibility<br/>recency + size}}
  E --> H2{{Human picks references}}
  H2 --> DR[Draft<br/>Claude citations API]
  D --> DR
  DR --> C{{Code: every number in its source?<br/>every statement cited?}}
  C --> RV{{Human review gate<br/>confirm numbers one by one,<br/>decide every flag}}
  RV --> OUT[Word + Markdown + source log]
```

The double-bordered boxes are deterministic code or human steps. Everything that decides **eligibility** or **whether
a fact is supported** runs as code. The model reads, searches, scores relevance and writes; it never gets the
last word on facts.

## Who does what

| Step | Agent (autonomous) | Code (deterministic) | Human (authority) |
|---|---|---|---|
| Library | Extracts records, names issues | Verifies quotes, detects conflicts, missing CPARS, age | Resolves issues, sends follow-ups |
| Intake | Pulls rules from Section L/M | Checks each quote exists in the RFP; derives the recency cutoff | Edits and confirms the checklist |
| Search & score | Plans searches, re-searches gaps, scores relevance | Applies recency and size rules; hides contract value | Picks the references |
| Draft | Writes cited narratives, inserts placeholders | Flags unsourced statements, numbers not in their source, self-reported claims | — |
| Review | — | Enforces dwell time, blocks export while anything is open | Confirms numbers, decides flags, edits text |
| Submit | Exports text and source log | — | Calls references, signs, submits |

## Repairing inference errors

| Error | How it's recognized | How it's repaired |
|---|---|---|
| Misread RFP rule | Every rule shows its RFP quote, marked ✓ if code found it in the RFP | Edit the field before confirming |
| Missed a good contract | Ranking shows reasons and evidence; every contract is listed, including ineligible ones | Tick it, untick another |
| Over-rates a flashy contract | Per-area scores with evidence; a bias note shows where the largest contract ranked | Reorder the choice |
| Invented or wrong number | Code check: the number isn't in the cited text, so it's flagged | Edit it to match the source, or keep it with a written basis |
| Statement with no source | Shown in red; it blocks export | Edit, give the basis, or remove |
| Conflicting sources | Shown as a `[CONFLICT]` placeholder that can't be overridden | Edit to the verified value |
| Stale contact or partner data | Record issue carried into review | Mark handled (with note) or drop the reference |

## Tenant isolation (prototype → production)

| Concern | Prototype | Production plan |
|---|---|---|
| Storage | `data/tenants/<id>/`, path-guarded `TenantStore` | Separate bucket per tenant, per-tenant KMS keys |
| Search | One BM25 index object per tenant | One vector index or namespace per tenant |
| Access | `X-Tenant` header simulates sign-in; projects store their owner and are refused to other tenants (404) | SSO (SAML/OIDC) and role-based access per company |
| Model data use | API calls only; no fine-tuning | Zero-data-retention terms; no training on customer data |
| Hosting | Local machine | FedRAMP-authorized cloud (e.g. AWS GovCloud), NIST SP 800-171 controls for CUI, CMMC Level 2 readiness for defense customers |
| Partner data | Flagged when notes show consent is missing | Consent status stored per document and enforced at retrieval |

## Cost model

Every call is logged with its tokens and cost (`.state/usage.jsonl`). The Submit screen shows the measured cost of
the current volume, and `scripts/evaluate.py` reports cost per step and an estimated per-RFP figure to compare
with the deck's ~$0.60. The one-time library check is a separate, per-contract cost that is re-run only when a
contract's documents change (records are cached by a hash of their documents).
