# Volleyball Strategy Advisor

> Tactical analysis and strategy support grounded in volleyball-specific sports-science research

**Category:** Sports Science / Tactical Analytics

A skill supporting coaches, players, and analysts with volleyball tactical
strategy: offensive-system design (5-1, 6-2, 4-2), serve-receive formations,
blocking schemes (read vs commit), back-row defensive schemes, data-driven
performance evaluation (side-out %, hitting efficiency, reception quality),
opponent-tendency analysis, and periodized training-session design - grounded
in established volleyball coaching science and match-analytics research.

## Status

**Production-ready / open-source standard.** Fully implemented as a runnable,
deterministic skill with a chain-of-thought router, a modular tool registry,
JSON-schema-validated tools, RAG-grounded generation, lifecycle hooks,
structured logging, type-safe configuration, and a full test + evaluation
harness. No placeholders, no stubs, no TODOs.

## Architecture

A **modular skill-registry pattern** with a **chain-of-thought router**:

```
SKILL.md  ->  VolleyballStrategyRuntime  ->  Router  ->  ToolRegistry  ->  specialist tools
                                                v  Hooks (EventBus/Lifecycle/logging)
                                                v  RAG (verbatim reference grounding)
                                                v  Config + References + Assets (schemas)
```

- **Router** (`tools/router.py`): explainable, deterministic intent classifier
  with an optional LLM override, flag-gating, adaptive threshold selection,
  meta-tool pruning, and a visible chain-of-thought trace.
- **Tools** (`tools/tactics/*`, `tools/meta/*`): 7 specialist + 2 meta tools,
  each with input/output JSON schemas and a deterministic `run()` grounded in
  `references/`.
- **Runtime** (`tools/runner.py`): routes -> runs -> validates -> RAG-grounds
  -> guards -> responds.
- **RAG** (`tools/rag.py`): deterministic retriever surfacing verbatim
  operational principles from `references/` as a `grounding` block on every
  tool output - rationale is verifiable, not asserted.
- **Context-window management** (`tools/token_budget.py`): token estimator +
  `full`/`compact`/`executive` output modes with optional `token_budget` that
  progressively compacts results (the recommendation is never changed).
- **Observability**: structured JSON-line logging to stderr and, optionally, to
  `.logs/volleyball_<date>.jsonl` (`VOLLEYBALL_FILE_LOGGING=1` or
  `VOLLEYBALL_LOG_FILE`).
- **Hooks** (`hooks/`): pub/sub `EventBus`, `LifecycleHooks`, JSON-line logging.
- **Config** (`config/`): layered type-safe `Settings` + schema validator.
- **References** (`references/`): 7 knowledge docs + prompt templates (RAG source).
- **Nested contracts** (`tools/schemas.py` + extended `config/schema.py`): the four
  decision tools carry a nested `scoring` contract (ranked `label`+`score`
  options + `best_band` enum) and an optional nested `grounding` contract, so
  strict validation enforces structure - not just top-level keys.
- **Assets** (`assets/`): JSON schemas + registry manifest + system diagram + eval rubric.

See `assets/system-diagram.md` and `assets/decision-flow.md` for full detail.

## Core capabilities & tools

| Capability | Tool | Methodology |
|---|---|---|
| Offensive systems (5-1/6-2/4-2) | `offensive_system` | Offensive-system theory |
| Serve-receive formations | `serve_receive` | Serve-receive formation & passing-efficiency analytics |
| Blocking schemes | `blocking` | Read vs commit blocking (trade-off matrix) |
| Back-row defense | `defense` | Perimeter / rotation / man-up formation theory |
| Performance analytics | `analytics` | KPI evaluation via weighted MCDA (volleyball sabermetrics) |
| Training design | `training` | Bondarchuk/Matveyev periodization |
| Opponent analysis | `opponent` | Notational-analysis tendency mapping |
| Multi-area game plan | `plan` | Cross-framework orchestration (fallback) |
| Domain guardrails | `guardrail` | Scope/safety disclaimer enforcement |

Every tactical recommendation is produced via a **weighted Multi-Criteria
Decision Analysis (MCDA) model** that names its methodology, criteria, and
weights so outputs are auditable and consistent across sessions. All citations
resolve to a canonical registry (`tools/citations.py`) sourced from two
knowledge files - `SECOND-BRAIN-KNOWLEDGE-PAPER.md` and the deeper
`RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` (each paper mapped to a methodology area
and the concrete tool + logic it grounds) - so the skill never fabricates a
source.

## Quick start

```bash
# 1. (optional) create a venv and install optional extras
python -m pip install -e ".[all]"

# 2. verify the environment + regenerate assets + smoke test
python scripts/setup.py

# 3. run an advisory
python scripts/run.py "Build a complete game plan" \
  --profile scripts/examples/sample_profile.json

# 4. validate & evaluate
python scripts/validate.py
python scripts/evaluate.py
python -m pytest tests/ -q
```

The core runtime has **zero hard runtime dependencies** (stdlib only). YAML
config, the LLM router, pytest/hypothesis, and ruff/mypy (lint) are optional.

## Programmatic use

```python
from tools.runner import advise

result = advise(
    "Recommend a blocking scheme against a fast predictable setter",
    roster_profile={"block_height": "high", "block_timing": "high",
                    "court_awareness": "high", "opp_attack_tempo": "fast",
                    "opp_setter_tendency": "predictable",
                    "opp_attack_diversity": "low"},
)
print(result["sections"]["blocking"]["recommended_scheme"])  # e.g. "commit_blocking"
print(result["chain_of_thought"])                            # routing trace

# context-window aware: compact to fit a token budget
result = advise("Build a complete game plan", roster_profile={...},
                output_mode="compact", token_budget=2000)
print(result["output_mode"], result["estimated_tokens"])
```

## Configuration

Type-safe, layered config (`config/settings.py`): `defaults.yaml` ->
`config/local.yaml` -> `VOLLEYBALL_*` environment variables. See `.env.example`
for all options (LLM parameters + 9 feature flags).

## Project files

| File | Purpose |
|---|---|
| `SKILL.md` | Canonical skill registry + routing + execution protocol + guardrails |
| `CLAUDE.md` | Operating instructions for Claude when building/running this skill |
| `PROJECT-detail.md` | Detailed functional and technical specification |
| `SECOND-BRAIN-KNOWLEDGE-PAPER.md` | Curated research-paper reading list |
| `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` | Application-focused knowledge base (papers -> tool logic) |
| `tools/citations.py` | Canonical citation registry (no fabricated sources) |
| `PROJECT-DEVELOPMENT-PHASE-TRACKING.md` | Phased build tracker (100% complete) |
| `DEVELOPMENT-TRACKING.md` | Agent memory / development progress log |
| `config/`, `hooks/`, `tools/`, `references/`, `assets/`, `scripts/`, `tests/` | Implementation |
| `Dockerfile`, `.dockerignore` | Production container (non-root, smoke-tested at build) |
| `SECURITY.md`, `CODE_OF_CONDUCT.md` | Open-source community & security policy |

## License

MIT (see `pyproject.toml` and `LICENSE`).