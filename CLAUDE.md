# Notes for Claude Code (and teammates)

Prototype for a class project: an agent that keeps a federal contractor's past performance records current and
drafts the past performance volume with a source on every claim. See README.md and docs/ARCHITECTURE.md.

## Run
- `pip install -r requirements.txt`, `cp .env.example .env` and add ANTHROPIC_API_KEY, then `python -m fps` (http://localhost:8000).
- UI work without credits: `FPS_LLM=fake python -m fps` (offline stub, NOT real inferences; a red banner shows).
- Tests (offline): `python -m pytest -q tests/`. Real-model evaluation: `python scripts/evaluate.py`.

## Ground rules for changes
- Facts are decided by code, not the model: eligibility (`matching.eligibility`), quote and number checks (`grounding.py`),
  and the export gate (`review.gate`). Don't move those decisions into prompts.
- Never add an "approve all" or bulk-confirm path to the review. Every key number is confirmed one at a time after its
  source is shown (MIN_DWELL_MS), and every flag needs a logged decision.
- All reads go through `TenantStore` (one tenant per instance). Never read `data/tenants/*` directly or build a cross-tenant index.
- `data/TRAPS.md` is the evaluation answer key. It must never be indexed or shown to the agent.
- Prompts start with a `[TASK:<name>]` tag; `fake_llm.py` dispatches on the task name, so keep tags stable.
- The replay cache (`.cache/llm/`) is keyed on the exact request. Changing a prompt invalidates the cached demo outputs,
  so re-run `scripts/evaluate.py` before recording.
- Frontend is plain JS in `web/` with no build step. Keep it that way.

## Layout
`fps/` backend · `web/` UI · `data/` synthetic data · `scripts/` check_api + evaluate · `tests/` · `docs/`
