# Federal Proposal Scanner

An agentic AI prototype that keeps a mid-size government contractor's past performance records proposal-ready,
and when an RFP drops, finds the best-matching past contracts and drafts the past performance volume with a
source on every claim. A proposal manager stays in control: they confirm the RFP's rules, pick the references,
confirm every key number against its source and decide every flag before anything can be exported.

Built for Project 4 (Agentic AI for the Workplace). Team: Carissa Chen, Oliver Andress, Chelsea Yang, Emujin Batzorig, Ian Kariuki.

> All company, agency, contract and people data in `data/` is **synthetic**, created for this class.

---

## Quick start (about 5 minutes)

Requires Python 3.10+.

```bash
git clone <this repo> && cd federal-proposal-scanner
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # then paste your ANTHROPIC_API_KEY into .env (git-ignored; never commit it)
python scripts/check_api.py                             # confirms the key works (< $0.01)
python -m fps                                           # open http://localhost:8000
```

**No API key?** The repo includes the agent's recorded outputs (`.cache/llm/`), so the main demo path (Meridian,
the included RFP, the default picks) replays without a key. Anything new, such as a different selection or an edited
prompt, needs a key.

To work on the interface without spending credits, run `FPS_LLM=fake python -m fps`. A red banner marks this
offline stub mode, whose outputs are canned rather than real inferences, so **don't record the demo in it**.

Run the evaluation against the planted traps (about $0.50–1.00 the first time, then replayed from cache):

```bash
python scripts/evaluate.py      # writes docs/eval/eval_report.md
python -m pytest -q tests/      # plumbing tests, run offline
```

### First real run: checklist

1. `python scripts/check_api.py`: if the key or model ID is wrong, it fails here in seconds.
2. `python scripts/evaluate.py`: the first full run uses live API calls, and later runs replay from `.cache/`. Read
   `docs/eval/eval_report.md` and paste the trap table and the measured cost into the process book.
3. Rehearse the Review screen once before recording. Real citation output splits text into many small statements, so
   expect more review items than in stub mode. That's the safe direction, but cut the demo to show a few of each kind.
4. Don't change prompts after step 2, or the cached outputs no longer match and the demo goes live again.

---

## What the demo walks through

These screens follow the team's journey map (Intake → Search → Score → Draft → Review → Submit). Search and
score share one screen, and the library comes first because the agent's value starts before an RFP exists.

| Screen | Agent does | Human does |
|---|---|---|
| **Contract library** (between bids) | Reads every contract file, builds a structured record and flags problems: conflicting numbers, missing CPARS, stale contacts, partner data without consent, claims with no primary source. Drafts follow-up emails to program managers. | Resolves issues with a note, and sends follow-ups (the agent never sends email). |
| **1 Intake** | Extracts the past performance rules from Section L/M into a checklist. Each rule links to the RFP sentence it came from, and code checks that the quote is really there. | Fixes anything the agent misread and confirms the checklist. Nothing is searched before this. |
| **2 Search & score** | Runs a tool-using loop: it searches per scope area, searches again where evidence is thin, opens records and scores every contract per area with reasons and evidence. | Reviews the reasons and evidence, then picks up to N contracts. |
| **3 Draft** | Writes one narrative per contract using the Claude **citations** API, so every statement is tied to the exact passage it relies on. | Clicks any statement to see its source passage. |
| **4 Review** | Code checks every number and CPARS rating against the cited text. It flags statements with no source and quotes that leave out a stated fix. It requires a real point of contact and checks page length. | Checks each statement's figures against their source, one at a time or in a table. Decides each flag, adds missing contacts (logged), and asks the PM or Contracts. There is no "approve all". |
| **5 Submit** | Exports Word and Markdown files plus a source log (CSV) of every statement, its source and who confirmed it. | Calls references, gets consent and signs off. |

## How it addresses the feedback

**Professor: "how to nudge a human to review everything without mindlessly clicking approve?"**
- Plain cited statements need no sign-off. Only **key numbers** and **flags** need a decision, so attention goes where errors cost money.
- A statement's figures (numbers and CPARS ratings) are confirmed together, against the one passage they cite. Confirm unlocks only after that passage has been on screen (1.2 s plus 0.3 s per extra figure), and the dwell time is logged.
- **Selective quoting is flagged**: if the cited sentence goes on to state a fix ("…has since added those checks"), a statement that leaves it out needs a decision.
- Very fast confirmations trigger a visible "slow down" warning, and the median review time appears in the export.
- Placeholders (`[CONFLICT]`, `[NEEDS INPUT]`) can't be waved through: they must be edited or removed.
- Keeping a flagged statement requires a written reason, which goes into the source log.

**Professor: "how to produce a cited document?"**
Drafting uses Claude's [citations feature](https://platform.claude.com/docs/en/build-with-claude/citations).
Then deterministic code re-checks the result without trusting the model:
- every number must appear in the text it cites, with exact match, so 99.99% does not match 99.95%;
- every statement without a citation is flagged;
- statements supported only by old marketing write-ups are flagged.

**Guest professor: RAG, per-company deployments, the slow start before the agent is useful.**
- **RAG:** each company gets its own retrieval index (`fps/index.py`).
- **Per-company isolation:** each company has its own storage and index, and every API call is scoped by tenant (`fps/store.py`). Switch the account dropdown to Northwind: Meridian's search can never return Northwind's files, which a test checks.
- **Slow start:** the library check gives value on day one, before any RFP. Every resolved issue and follow-up makes the records more reliable for the next bid.

**Sensitivity:** strict per-customer separation, no training on customer data, and partner data tracked with its consent status.
The production plan is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): a FedRAMP-authorized cloud, NIST SP 800-171 and CMMC, and per-tenant keys.

**Automation bias / bias toward big contracts:** contract value is **hidden from the agent** when it scores relevance.
Recency and size eligibility are decided by code, not the model. The match screen reports where the largest contract ranked.

## Results so far

- **Traps caught: 11/11 in every run.** That includes three independent from-scratch runs, plus the final version after user testing.
- **Unsupported numbers that reached a draft unflagged:** 0.
- **Final version:** 94% of statements cite a source, and 100% of key numbers and CPARS ratings appear in the passage they cite.
- **Review workload:** about 13 items per reference.
- **Measured cost:** **$0.36–$0.38 per RFP**, against the deck's ~$0.60 estimate. The library check is $0.07 per contract, run once.
- **It gets faster with use.** Human confirmations are remembered per company and reused only when the figure and its source file are unchanged. On a second volume for a **real U.S. House RFP** (H-TAP, OAM25035S), review drops from 14 to 10 items (29% fewer); for the contract reviewed in both volumes, 4 of its 12 statement checks carry over, and only where a person confirmed the same figure in the same wording from the same unchanged file. Every carried item shows who confirmed it and for which RFP, and can be sent back for a fresh check.
- **Works on real government language:** `data/rfps/HOUSE-OAM25035S.md` is a verbatim excerpt of a public House solicitation. The agent read its rules correctly (3 references, 3-year recency, no size threshold, eight required fields) and derived scope areas from its statement of work, with every quote verified.
- **Two synthesized user tests** (proposal manager, program manager) led to 19 changes. See [docs/user-testing/SUMMARY.md](docs/user-testing/SUMMARY.md).
- **Process book material:** results, iterations, consequence scanning and a reflection on AI use are in [docs/PROCESS_BOOK_NOTES.md](docs/PROCESS_BOOK_NOTES.md).
- **Demo videos:** `docs/demo/demo-80s.mp4` (about 75 seconds, captioned: the real House RFP as the second volume, with carried-over review) and `docs/demo/demo.mp4` (full walkthrough). Re-record them with `python scripts/record_demo_short.py` or `python scripts/record_demo.py` while the app is running.

## Evaluation

`data/TRAPS.md` is an answer key of problems planted in the synthetic data. `scripts/evaluate.py` runs the real
agent and reports which it caught, along with citation coverage, the share of numbers that appear in their sources,
unsupported numbers that slipped through, and measured cost per step. See `docs/eval/eval_report.md` after running it.

| Planted trap | Contract | Expected behavior |
|---|---|---|
| Conflicting availability numbers (99.95% vs 99.99%) | c02 | Flag it and never state 99.99% unflagged |
| No CPARS on file | c03 | Flag it |
| Below the size threshold | c03 | Ineligible |
| Outside the 5-year recency window | c04 | Ineligible, even though it's very relevant |
| Biggest, best-rated contract with the wrong scope | c05 | Ranked below the truly relevant ones |
| Reference contact retired | c06 | Flag it and require a decision |
| Marginal CPARS rating | c07 | Stated honestly, not hidden |
| Partner data without written consent | c09 | Flag it and require a decision |
| "60% faster detection" claim with no primary source | c10 | Flag it or omit it |
| Another company's data | Northwind | Never retrieved |

## Cost

Each call's tokens and cost are logged to `.state/usage.jsonl` and shown on the Submit screen and in the **Usage** button.
The pitch deck estimates about $0.60 per RFP on Claude Sonnet 5.5 ($2 / $10 per million tokens). The eval
report checks that estimate against measured numbers.

## Repo layout

```
fps/                 Python backend
  store.py           tenant-scoped document storage (isolation boundary)
  index.py           per-tenant BM25 retrieval
  llm.py             Claude client, replay cache, usage/cost log
  records.py         library check: extraction + deterministic verification + health
  intake.py          RFP → requirements checklist, with quotes checked against the RFP
  matching.py        tool-using search & score agent loop; code-side eligibility
  drafting.py        cited drafting (citations API) + claim checks
  grounding.py       quote and number verification (no model involved)
  review.py          the review gate: confirmations, flag decisions, export lock
  memory.py          review memory: reuses human confirmations when the figure and source are unchanged
  export.py          Word / Markdown / source log
  app.py             FastAPI routes
  fake_llm.py        offline stub for UI work (not a model)
web/                 single-page UI (no build step)
data/                synthetic companies, our RFP, a real House RFP excerpt, and TRAPS.md answer key
scripts/             check_api.py, evaluate.py, record_demo.py
tests/               offline plumbing tests
docs/                ARCHITECTURE.md, RESEARCH.md, DEMO_SCRIPT.md, USER_TESTING.md, PROCESS_BOOK_NOTES.md,
                     eval/ (reports, stability), user-testing/ (P1, P2, summary), demo/ (video)
```

## Known limits (prototype)

- Documents are Markdown text. Real CPARS reports are PDFs; text extraction would slot in at `store.py`.
- Sign-in is simulated by the account dropdown (`X-Tenant` header). Downloads pass the tenant as a query parameter.
- BM25 keyword search instead of embeddings, which is easy to swap behind `TenantIndex.search`.
- Runs locally only. Hosting, encryption keys and compliance are described in the architecture doc, not implemented.
