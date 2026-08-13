# PROJECT-DEVELOPMENT-PHASE-TRACKING.md - Volleyball Strategy Advisor

> Phased build tracker. All phases are **100% complete**. This file is the
> single source of truth for build progress; the legacy
> `DEVELOPMENT-TASK-BY-PHASES.md` is superseded by this tracker.

| Status legend | Meaning |
|---|---|
| OK | Completed & verified |
| WIP | In progress |
| -- | Not started |

---

## Phase 0 - Foundation & Architecture OK 100%
**Goal:** Production-grade skill skeleton (config, hooks, tools, registry, router).

- OK Type-safe, layered configuration (`config/settings.py`, `config/schema.py`,
  `config/defaults.yaml`).
- OK Lifecycle hooks: `EventBus`, `LifecycleHooks`, structured JSON logging
  (`hooks/`).
- OK Tool base abstractions with JSON-schema input/output validation
  (`tools/base.py`).
- OK Tool registry with uniqueness enforcement + manifest (`tools/registry.py`).
- OK Chain-of-thought router with adaptive selection, flag-gating, meta-tool
  pruning, fallback (`tools/router.py`).
- OK Optional LLM adapter with retries/timeout and graceful fallback to
  deterministic classifier (`tools/llm_adapter.py`).
- OK End-to-end runtime (`tools/runner.py`) with per-request `ToolContext`.

## Phase 1 - Tactical Knowledge Base OK 100%
**Goal:** Domain knowledge grounded in the research knowledge base.

- OK `references/offensive_system.md` - 5-1/6-2/4-2 theory.
- OK `references/serve_receive.md` - serve-receive formations + passing
  efficiency.
- OK `references/blocking.md` - read vs commit blocking.
- OK `references/defense_formations.md` - back-row defensive formations.
- OK `references/analytics_metrics.md` - side-out/hitting-efficiency/reception
  KPI normalisation anchors + MCDA.
- OK `references/periodization.md` - Bondarchuk/Matveyev applied to volleyball.
- OK `references/opponent_analysis.md` - notational-analysis tendency mapping.
- OK `references/prompt_templates.md` - reusable grounding templates.
- OK `ReferencesLoader` with in-memory fallback for minimal deployments.

## Phase 2 - Offensive Systems OK 100%
**Goal:** Offensive-system design with explicit scoring.

- OK `offensive_system` tool: 5-1/6-2/4-2 MCDA scoring
  (setter_consistency, offensive_diversity, hitter_load_balance,
  tempo_capability, substitution_flexibility, setter_demand_avoid).
- OK Feasibility gate (6-2/4-2 require >=2 setters) and preferred-system honour.
- OK Rotation/lineup configuration + attack-tempo alignment per system.

## Phase 3 - Serve Receive & Defensive Systems OK 100%
**Goal:** Serve-receive formations + blocking/defense with explicit trade-offs.

- OK `serve_receive` tool: W/U/3-person/2-person MCDA scoring
  (coverage, transition_speed, passing_accuracy, seam_risk_avoid, serve_match,
  capability_match) + passing strategy.
- OK `blocking` tool: read/commit/hybrid MCDA scoring
  (positioning_accuracy, deception_resistance, bluff_discouragement,
  tempo_match, capability_match, setter_tendency_match, diversity_match) +
  trade-off matrix.
- OK `defense` tool: perimeter/rotation/man-up/base MCDA scoring
  (line_coverage, seam_coverage, tip_coverage, transition_to_offense,
  zone_match, tip_match, capability_match) + block-defence alignment.

## Phase 4 - Analytics & Training OK 100%
**Goal:** Data-driven evaluation and training design.

- OK `analytics` tool: side-out %, hitting efficiency, reception quality
  tier-specific normalisation + weighted MCDA composite + per-metric
  findings/actions.
- OK `training` tool: periodized microcycle generation (accumulation /
  intensification / realization / recovery) with match-day taper, weekly load
  profile, and jump/contact-load guardrails.

## Phase 5 - Opponent & Orchestration OK 100%
**Goal:** Opponent analysis + multi-area orchestration.

- OK `opponent` tool: setter/attack/serve/block readiness/tip tendency ->
  exploitable-adjustment mapping, prioritised.
- OK `plan` meta-tool: cross-framework orchestration / fallback.
- OK `guardrail` meta-tool: domain guardrails + disclaimer enforcement.

## Phase 6 - Engineering Quality OK 100%
**Goal:** Production-grade reliability, validation, and observability.

- OK Input/output JSON-schema validation (`config/schema.py`); bool/int
  disambiguation fixed.
- OK Static asset schemas + registry manifest (`assets/schemas/`,
  `assets/registry-manifest.json`) - single-sourced via
  `scripts/generate_assets.py`.
- OK System diagram + decision-flow docs (`assets/system-diagram.md`,
  `assets/decision-flow.md`).
- OK Graceful fallbacks: router LLM failure -> deterministic; tool errors
  isolated per-tool; guardrail failure -> raw output; disabled flags gated.
- OK Structured JSON-line logging (request_id, tool, elapsed_ms, events).
- OK No placeholders, no stubs, no TODOs.

## Phase 7 - Testing, Evaluation & Packaging OK 100%
**Goal:** Validate against scenarios; package for distribution.

- OK Unit + integration tests (`tests/test_skill.py`) - 12 tests, all passing.
- OK Validation script (`scripts/validate.py`) - config + tool contracts +
  asset sync + references; ALL GREEN.
- OK Setup script (`scripts/setup.py`) - env check, asset regen, smoke test.
- OK Evaluation runner (`scripts/evaluate.py`) - 5 varied tactical scenarios
  (Phase 5 test prompts) - ALL PASSED.
- OK CLI runner (`scripts/run.py`) + sample profile (`scripts/examples/`).
- OK `pyproject.toml`, `requirements.txt`, `.env.example`, `.gitignore`,
  `Makefile`, `.github/workflows/ci.yml`.
- OK Canonical `SKILL.md` (registry doc + routing + execution protocol +
  guardrails).
- OK Updated `README.md`, `CLAUDE.md`, `PROJECT-detail.md`.

## Phase 8 - Knowledge Depth & Production Hardening OK 100%
**Goal:** Deeper research grounding + open-source production hardening.

- OK `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` - 21 entries (>=20 distinct sources),
  each mapped to a methodology area and the concrete tool + logic it grounds.
- OK `tools/citations.py` - canonical citation registry; tools emit citations
  by reference (no fabricated sources).
- OK Citation-integrity validation (`scripts/validate.py` + `tests/`).
- OK Expanded test suite: `tests/test_production.py` (15 edge-case tests).
- OK `scripts/run.py --output` and `scripts/evaluate.py --report` (markdown).
- OK `LICENSE` (MIT), `CHANGELOG.md`, `CONTRIBUTING.md`, `docs/USAGE.md`.
- OK `SKILL.md` / `README.md` updated to reference the knowledge brain +
  registry.

## Phase 9 - RAG-Grounded Generation OK 100%
**Goal:** Verbatim-grounded rationale, verifiable against the knowledge base.

- OK `references/__init__.py` extracts structured `principles()`,
  `checklist()`, `citation_lines()` from each reference doc; methodology
  parser fixed.
- OK `tools/rag.py` `RagRetriever`: tool->reference map, query term-overlap
  scoring, top-k verbatim principles + applied checklist + supporting refs +
  source citations + grounding note.
- OK Runtime enriches every tool section (direct routing AND `plan`
  orchestration) with a `grounding` object; aggregate `result.grounding`.
- OK `tests/test_rag.py` (9 tests) incl. no-fabrication assertion: every
  surfaced principle exists verbatim in a real `references/*.md` doc.
- OK SKILL.md (new 3.7), README, docs/USAGE updated.

## Phase 10 - Property-Based Testing OK 100%
**Goal:** Mathematically prove the decision models' invariants rather than
spot-test.

- OK `tests/test_properties.py` - Hypothesis-driven property tests for:
  - core MCDA: bounds in [0,1], monotonicity (raising a score never lowers the
    result), weight scale-invariance, boundary (all-0->0, all-1->1),
    determinism;
  - `threshold_label`: exhaustive over a 1000-step grid, bands exhaustive &
    monotonic;
  - `rank_options`: descending order, top is the argmax;
  - per-tool selection-consistency: the recommended option equals the
    highest-scoring option of the tool's own MCDA table, across generated
    schema-valid roster profiles (offensive_system, serve_receive, blocking,
    defense); scores in [0,1]; `best_band` valid;
  - analytics: performance_score in [0,1], bands valid, findings non-empty;
  - training: RPE/contact in [0,1], phase valid;
  - opponent: priorities valid;
  - cross-cutting: citations resolve to the registry, RAG grounding verbatim,
    JSON-serialisable, determinism.
- OK Seeded fuzz fallback when Hypothesis is absent; `hypothesis>=6.0` in the
  `test`/`all` extras.

## Phase 12 - Open-Source Polish & Deep Contracts OK 100%
**Goal:** Close the final "could-go-further" gaps: deep nested output contracts,
a real model-graded eval harness, a production container, and community files.

- OK **Nested output contracts**: validator now supports `additionalProperties`,
  `oneOf`, `anyOf`, `const`, `minProperties`, `maxProperties`; shared schema
  fragments (`tools/schemas.py`) give the four decision tools a nested `scoring`
  contract (ranked `label`+`score` options + `best_band` enum) and an optional
  nested `grounding` contract. Strict validation now enforces structure, not just
  top-level keys.
- OK **Model-graded eval harness** (`scripts/eval_model_graded.py` +
  `assets/eval_rubric.json`): 6-dimension rubric; structural dims deterministic,
  subjective dims LLM-graded when configured else heuristic fallback; never
  hard-fails. ALL PASSED (>= 0.8 threshold) in heuristic mode.
- OK **Production container**: `Dockerfile` (non-root, build-time smoke test,
  `[all]` extras) + `.dockerignore`.
- OK **Community files**: `SECURITY.md`, `CODE_OF_CONDUCT.md`.
- OK `tools/llm_adapter.call_llm_json` generic JSON-completion helper (retries +
  timeout + graceful `LLMUnavailableError`).
- OK `tests/test_eval_and_contracts.py` (14 tests).
- OK Makefile `eval-graded` + `docker`; CI runs the model-graded eval.

---
## Phase 11 - Production Hardening v1.1 OK 100%
**Goal:** Close real production gaps found in a critical re-audit: feature-flag
honoring, context-window/token management, file observability, and grounding
citation integrity.

- OK **Feature-flag honoring hardened**: `enable_chain_of_thought_routing` now
  blanks the routing trace when off; `include_citations` now strips citations
  from outputs when off. (Both were previously declared but unenforced.)
- OK **Context-window / token management** (`tools/token_budget.py`): dependency-
  free token estimator + `full`/`compact`/`executive` output modes; `advise(...)`
  progressively compacts to fit a `token_budget` without changing the
  recommendation; `RunResult` carries `output_mode` + `estimated_tokens`.
- OK **File-based observability**: optional JSON-line file logging to
  `.logs/volleyball_<date>.jsonl` via `VOLLEYBALL_FILE_LOGGING=1` or
  `VOLLEYBALL_LOG_FILE`; handlers closed on reconfiguration (leak fix).
- OK **Grounding citation integrity**: `scripts/validate.py` now also asserts
  every RAG `source_citation` resolves to the canonical registry.
- OK Runtime resolves settings live per-run so env/flag changes propagate to the
  cached runtime singleton.
- OK `__main__.py` convenience entry; `docs/examples/` sample output.
- OK Ruff + mypy config; `dev` extra; CI lint job.
- OK `tests/test_production_hardening.py` (12 tests) + strengthened
  `tests/test_rag.py` (grounding-citation no-fabrication test).

---
## Verification commands (all green)

```bash
python scripts/setup.py        # env + assets + smoke test
python scripts/validate.py     # config + tool contracts + asset sync + references
python scripts/evaluate.py     # 5 tactical scenarios
python -m pytest tests/ -q     # 76 unit/integration/production/RAG/property/hardening/eval-contract tests
python tests/test_skill.py     # standalone (no pytest)
```

## Overall completion

- **All phases (0-12): 100% complete.**
- **All planned tasks: OK.**
- **No outstanding work, no placeholders, no TODOs.**
- **76 tests passing; validate ALL GREEN; evaluate ALL PASSED; model-graded eval ALL PASSED.**