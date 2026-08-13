# Usage Guide - Volleyball Strategy Advisor

A practical guide to running, configuring, and extending the skill.

## 1. Quick start

```bash
# (optional) install extras: yaml config, optional LLM router, pytest, hypothesis
python -m pip install -e ".[all]"

# verify environment + regenerate asset schemas + smoke test
python scripts/setup.py

# run an advisory
python scripts/run.py "Build a complete game plan" \
  --profile scripts/examples/sample_profile.json --output out.json
```

## 2. CLI reference

| Command | Purpose |
|---|---|
| `python scripts/run.py "<request>" [--profile p.json] [--tools a b] [-o out.json]` | Run the skill; print or write JSON. |
| `python scripts/validate.py` | Config + tool contracts + citation integrity + asset sync + references. |
| `python scripts/evaluate.py [-r report.md]` | 5 tactical scenarios; optional markdown report. |
| `python scripts/setup.py` | One-shot local setup + smoke test. |
| `python scripts/generate_assets.py` | Regenerate `assets/` schemas + manifest from the registry. |
| `python -m pytest tests/ -q` | 76 unit/integration/production/RAG/property/hardening/eval-contract tests. |
| `python scripts/eval_model_graded.py [-r report.md] [--use-llm]` | Model-graded rubric evaluation (6 dims); LLM-grades subjective dims when `--use-llm` + `OPENAI_API_KEY`, else heuristic fallback. |
| `make docker` / `docker build -t volleyball-strategy-advisor .` | Build the production container image (non-root, smoke-tested at build). |
| `python tests/test_skill.py`, `tests/test_production.py`, `tests/test_production_hardening.py`, `tests/test_eval_and_contracts.py` | Standalone test runners (no pytest). |

## 3. Programmatic use

```python
from tools.runner import advise

result = advise(
    "Recommend a blocking scheme against a fast predictable setter",
    roster_profile={
        "block_height": "high", "block_timing": "high",
        "court_awareness": "high", "opp_attack_tempo": "fast",
        "opp_setter_tendency": "predictable", "opp_attack_diversity": "low",
    },
)
# result keys: request, request_id, routing, chain_of_thought, fallback,
#             sections (per tool, incl. `grounding`), grounding (aggregate),
#             guardrails, disclaimer, errors
print(result["sections"]["blocking"]["recommended_scheme"])
print(result["sections"]["blocking"]["scoring"])   # MCDA criteria/weights/scores
print(result["chain_of_thought"])                  # routing trace
```

## 4. RAG-grounded output

Every tool section carries a `grounding` object with the verbatim operational
principles retrieved from `references/*.md`, the applied checklist, supporting
references, and source citations - so each recommendation is auditable against
the knowledge base (deterministic; no LLM). See `tools/rag.py` and
`tests/test_rag.py`.

## 5. Output structure

```json
{
  "request": "...",
  "request_id": "...",
  "routing": { "selected": [...], "chain_of_thought": [...], "fallback": false },
  "chain_of_thought": [...],
  "sections": {
    "<tool>": {
      "recommended_*": "...",
      "scoring": { "method": "weighted MCDA", "weights": {...}, "options": [...], "best_band": "..." },
      "rationale": "Using a weighted MCDA scoring model over ...",
      "methodology": "...",
      "citations": ["..."],
      "grounding": { "primary_reference": "...", "methodology": "...", "retrieved_principles": [...], "applied_checklist": [...] },
      "guardrails": [...],
      "disclaimer": "..."
    }
  },
  "guardrails": [...],
  "disclaimer": "...",
  "errors": []
}
```

Per-tool JSON schemas are mirrored in `assets/schemas/<tool>.json`.

## 5b. Context-window management (output modes & token budget)

`advise(..., output_mode=, token_budget=)` controls how much of the supporting
evidence is surfaced. The recommendation itself is never changed.

| Mode | Surfaces |
|---|---|
| `full` (default) | Everything: full MCDA option tables, all RAG principles, all citations, full chain-of-thought. |
| `compact` | Decision + top-3 MCDA options + top-1 RAG principle + 3 citations + first-sentence rationale + 2 guardrails. |
| `executive` | Decision + best_band + one-line rationale + top finding (analytics) + disclaimer only. |

When `token_budget` is set, the runtime downgrades `full -> compact -> executive`
until the estimated tokens fit (executive is the floor; an over-budget
executive result sets `budget_exceeded: true` and appends an error note). Every
result carries `output_mode` and `estimated_tokens`.

```python
from tools.runner import advise
r = advise("Build a complete game plan", roster_profile={...},
           output_mode="full", token_budget=1500)
# r["output_mode"] may be "compact" if full exceeded 1500 tokens
```

## 5c. Observability (file logging)

Structured JSON-line logging goes to stderr by default. For production
observability, enable file logging:

```bash
export VOLLEYBALL_FILE_LOGGING=1            # writes .logs/volleyball_<date>.jsonl
# or an explicit path:
export VOLLEYBALL_LOG_FILE=/var/log/volleyball.jsonl
```

Each line is a JSON object (`ts, level, logger, message` + `request_id`, `tool`,
`event`, `elapsed_ms`). Handlers are closed on reconfiguration (no resource leak).

## 6. Configuration

Layered (highest precedence last): `config/defaults.yaml` ->
`config/local.yaml` -> `VOLLEYBALL_*` env vars. See `.env.example`.

| Variable | Default | Notes |
|---|---|---|
| `VOLLEYBALL_ENVIRONMENT` | development | development/staging/production |
| `VOLLEYBALL_LOG_LEVEL` | INFO | DEBUG/INFO/WARNING/ERROR |
| `VOLLEYBALL_LLM_MODEL` | gpt-4o-mini | used by optional LLM router |
| `VOLLEYBALL_LLM_TEMPERATURE` | 0.2 | low = deterministic advice |
| `VOLLEYBALL_FLAG_*` | true | 9 feature flags (cot, fallback, logging, metrics, opponent, training, guardrails, citations, strict_schema) |
| `VOLLEYBALL_USE_LLM_ROUTER` | unset | set `1` + `OPENAI_API_KEY` to use an LLM for intent disambiguation (graceful fallback to deterministic on failure) |

## 6b. Model-graded evaluation

`scripts/eval_model_graded.py` grades each scenario's output against the rubric
in `assets/eval_rubric.json` (six dimensions: methodology_named, scoring_shown,
guardrails_present, grounding_verifiable, recommendation_specific,
domain_appropriate). Structural dimensions are always graded deterministically;
subjective dimensions are LLM-graded when `--use-llm` (or
`VOLLEYBALL_USE_LLM_EVAL=1`) + `OPENAI_API_KEY` are set, and otherwise receive a
documented conservative baseline. The harness never hard-fails without an LLM.

```bash
python scripts/eval_model_graded.py --report model-graded-report.md
# with an LLM grader:
VOLLEYBALL_USE_LLM_EVAL=1 python scripts/eval_model_graded.py --use-llm
```

## 6c. Container

A production `Dockerfile` ships a non-root, smoke-tested image:

```bash
docker build -t volleyball-strategy-advisor:latest .
docker run --rm volleyball-strategy-advisor:latest "Design an offensive system for a two-setter roster" \
  --profile scripts/examples/sample_profile.json
```
## 7. Extending

See `CONTRIBUTING.md`. The pattern: add a tool -> register -> add intent
signatures -> add reference doc + RAG mapping -> add knowledge-brain entry +
citation key -> regenerate assets -> validate + test.

## 8. Knowledge grounding

Two knowledge files feed the skill (operationalised, not just cited):
- `SECOND-BRAIN-KNOWLEDGE-PAPER.md` - curated reading list.
- `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` - application-focused: 21 entries, each
  mapped to a methodology area and the concrete tool + logic it grounds.

`tools/citations.py` is the canonical citation registry; the citation-integrity
validation guarantees the skill never emits a fabricated source.