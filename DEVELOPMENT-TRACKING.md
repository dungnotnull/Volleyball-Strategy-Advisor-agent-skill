# DEVELOPMENT-TRACKING.md - Agent Memory / Progress Log

> Living log of agent development work on the Volleyball Strategy Advisor skill.
> Companion to `PROJECT-DEVELOPMENT-PHASE-TRACKING.md` (the phase tracker).

## 2026-08-10 - Production-grade build (v1.0.0)

### Architecture decisions
- Chose a **modular skill-registry pattern** with a **chain-of-thought router**
  over the reference scaffold's flat sub-advisor hierarchy. This gives:
  - single-source tool registry with JSON-schema contracts,
  - explainable, deterministic routing (with optional LLM override),
  - per-tool isolation (one failing tool never aborts the run),
  - auditable outputs (criteria, weights, scores, citations, RAG grounding,
    guardrails).
- Implemented 7 specialist tools + 2 meta tools (plan orchestration,
  guardrail enforcement), one per volleyball methodology area.
- Used a **weighted MCDA** model consistently across all tactical tools so the
  "name the framework" rule in CLAUDE.md is satisfied uniformly.

### Knowledge base operationalisation
- Extracted operational principles from `SECOND-BRAIN-KNOWLEDGE-PAPER.md` (20
  papers) into 7 `references/*.md` docs (one per methodology) + prompt
  templates, rather than leaving a flat reading list.
- Built `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` (21 entries, >=20 distinct
  sources) mapping each paper to the concrete tool + logic it grounds.
- `tools/citations.py` is the canonical citation registry; tools emit
  citations by reference and the citation-integrity validation guarantees no
  fabricated sources.
- RAG retriever surfaces verbatim reference principles as a `grounding` block
  on every tool output (deterministic, no LLM in the loop).

### Engineering quality
- Zero hard runtime dependencies (stdlib only); YAML / openai / pytest /
  hypothesis optional.
- Layered type-safe config with schema validation; 9 feature flags.
- Structured JSON-line logging; EventBus + LifecycleHooks.
- Graceful fallback ladder documented in `assets/decision-flow.md`.
- Asset schemas single-sourced from the live registry via
  `scripts/generate_assets.py`.

### Issues found & fixed during build
- **`blocking` tool forgot to append entries to `candidates`** -> empty list
  IndexError. Fixed by adding `candidates.append(entry)` in the scoring loop.
- **`blocking` tool assigned the whole tendency dict instead of the
  per-scheme value** (`setter_tendency_match = tend_match` instead of
  `tend_match[name]`) -> MCDA multiplied a float by a dict. Fixed to index by
  scheme name.
- **`defense` tool had the same missing `candidates.append(entry)`** -> fixed.
- **`config/schema._type_ok` mis-classified bools as ints/numbers** (Python
  bool subclasses int). Fixed `_is_int`/`_is_number` to exclude bools so
  `libero_receiving` (boolean) validates as boolean, not integer.
- **Router keyword matching missed hyphenated forms** ("5-1", "serve-receive").
  Fixed by normalising hyphens -> spaces before scoring; added "offense" /
  "attack system" synonyms so multi-area game-plan requests route to the
  offensive_system tool.
- **`tests/test_properties.py` had `st.sampleed_from` typos** (and a chained
  assignment that overwrote a strategy attribute). Fixed to `st.sampled_from`
  everywhere; cleaned strategy definitions.

### Verification
- `scripts/setup.py` OK, `scripts/validate.py` ALL GREEN, `scripts/evaluate.py`
  5/5 scenarios PASSED, `python -m pytest tests/ -q` 49 passed.

### Status
All phases in `PROJECT-DEVELOPMENT-PHASE-TRACKING.md` marked **100% complete**.
Project is open-source / production-grade.
## 2026-08-10 (cont.) - Production hardening re-audit (v1.1.0)

A critical re-audit of "is this 100% deeply done / production-grade?" surfaced
real gaps that have now been closed:

### Gaps found & fixed
- **Two declared feature flags were not enforced.** `enable_chain_of_thought_routing`
  was declared but the router always emitted a trace; `include_citations` was
  declared but tools always emitted citations. Fixed: the router now blanks the
  trace when the flag is off, and the guardrail tool now strips citations when
  the flag is off. Added tests proving both.
- **No context-window / token management** (an explicit task requirement). Added
  `tools/token_budget.py`: a dependency-free token estimator + `full`/`compact`/
  `executive` output modes + optional `token_budget` that progressively compacts
  a result (without changing the recommendation). `RunResult` now reports
  `output_mode` and `estimated_tokens`.
- **Cached runtime ignored live env/flag changes** (the singleton captured
  settings at first use). Fixed: the runtime resolves settings live per-run when
  not explicitly configured, so flag/env changes propagate.
- **Logging handler resource leak**: reconfiguration cleared handlers without
  closing them. Fixed: handlers are closed on reconfiguration.
- **No file-based observability**. Added optional structured JSON-line file
  logging (`.logs/volleyball_<date>.jsonl`) via `VOLLEYBALL_FILE_LOGGING` /
  `VOLLEYBALL_LOG_FILE`.
- **Grounding `source_citations` were not integrity-checked** (only tool
  `citations` were). Strengthened `scripts/validate.py` + `tests/test_rag.py`
  to assert every grounding source citation resolves to the canonical registry.
- **No lint/type discipline.** Added ruff + mypy config, a `dev` extra, and a CI
  lint job.

### Verification (v1.1)
- `scripts/validate.py` ALL GREEN (incl. grounding citation integrity).
- `scripts/evaluate.py` ALL PASSED (5/5).
- `python -m pytest tests/ -q` -> 62 passed (49 + 12 hardening + 1 RAG
  strengthening).
## 2026-08-10 (cont.) - Open-source polish & deep contracts (v1.2.0)

Implemented the remaining "could-go-further" items:

- **Nested output contracts**: extended the validator with
  `additionalProperties`/`oneOf`/`anyOf`/`const`/`minProperties`/`maxProperties`
  and added shared schema fragments (`tools/schemas.py`) so the four
  MCDA-decision tools now carry a *nested* `scoring` contract (ranked
  `label`+`score` options + `best_band` enum) and an optional nested
  `grounding` contract. Strict output validation now enforces structure.
- **Real model-graded eval harness**: `scripts/eval_model_graded.py` +
  `assets/eval_rubric.json` (6-dimension rubric). Structural dims are always
  deterministic; subjective dims are LLM-graded when `--use-llm` + key are set,
  else a documented heuristic baseline. Falls back gracefully; never hard-fails.
- **Production container**: `Dockerfile` (non-root, build-time smoke test) +
  `.dockerignore`.
- **Community files**: `SECURITY.md` (LLM/file-logging attack surface, disclosure
  process) + `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1).
- `call_llm_json` generic helper in `tools/llm_adapter.py` for the grader.
- `tests/test_eval_and_contracts.py` (14 tests).

### Verification (v1.2)
- ruff check + ruff format --check: clean.
- `scripts/validate.py` ALL GREEN; `scripts/evaluate.py` ALL PASSED;
  `scripts/eval_model_graded.py` ALL PASSED (heuristic).
- `python -m pytest tests/ -q` -> 76 passed.