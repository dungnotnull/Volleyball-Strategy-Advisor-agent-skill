# Changelog

## [1.2.0] - 2026-08-10
### Added
- **Nested output contracts**: `config/schema.py` now supports
  `additionalProperties`, `oneOf`, `anyOf`, `const`, `minProperties`,
  `maxProperties`. Shared schema fragments (`tools/schemas.py`) give the four
  MCDA-decision tools a *nested* `scoring` contract (ranked options with
  `label`+`score` and a `best_band` enum) plus an optional nested `grounding`
  contract - so strict output validation now enforces structure, not just
  top-level keys.
- **Model-graded evaluation harness** (`scripts/eval_model_graded.py` +
  `assets/eval_rubric.json`): grades each scenario on six rubric dimensions.
  Structural dims are always deterministic; subjective dims are LLM-graded when
  `--use-llm` + `OPENAI_API_KEY` are set, else a documented heuristic fallback.
  Never hard-fails without an LLM.
- **Production container**: `Dockerfile` (non-root user, build-time smoke test,
  `[all]` extras) + `.dockerignore`.
- **Community files**: `SECURITY.md` (attack surface, LLM/file-logging notes,
  disclosure process), `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1).
- `scripts/llm_adapter.call_llm_json` generic JSON-completion helper (retries +
  timeout + graceful `LLMUnavailableError`) reused by the eval grader.
- `tests/test_eval_and_contracts.py` (14 tests): validator keywords, nested
  scoring/grounding contracts, and the model-graded eval heuristic path.
- Makefile `eval-graded` + `docker` targets; CI runs the model-graded eval.
- docs/USAGE sections for the eval harness and the container.

### Changed
- `compact` output mode now retains the MCDA `weights` so the decision model
  stays visible after compaction.
- README/USAGE/SKILL updated for the eval harness, container, and security.


All notable changes to the Volleyball Strategy Advisor skill are documented
here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-08-10
### Added
- **Context-window / token management** (`tools/token_budget.py`): dependency-free
  token estimator + `full`/`compact`/`executive` output modes. `advise(..., output_mode=, token_budget=)`
  progressively compacts a result (trims MCDA option tables, RAG principles,
  citations, rationale, chain-of-thought) to fit a token budget; the
  recommendation itself is never changed. `RunResult` now carries `output_mode`
  and `estimated_tokens`.
- **Feature-flag honoring hardened**: `enable_chain_of_thought_routing` now
  blanks the routing trace when off (behaviour unchanged); `include_citations`
  now strips citations from outputs when off. Previously both flags were
  declared but not enforced.
- **File-based observability**: optional structured JSON-line file logging to
  `.logs/volleyball_<date>.jsonl` via `VOLLEYBALL_FILE_LOGGING=1` or an explicit
  `VOLLEYBALL_LOG_FILE` path. Handlers are now closed on reconfiguration
  (resource-leak fix).
- **Grounding citation integrity**: `scripts/validate.py` now also asserts every
  RAG `source_citation` resolves to the canonical registry (no fabricated
  grounding sources).
- `__main__.py` convenience entry point; `docs/examples/` sample output.
- Ruff + mypy config in `pyproject.toml`; `dev` extra; CI lint job
  (`ruff check` + `ruff format --check`).
- `tests/test_production_hardening.py` (12 tests) covering flag honoring, output
  modes, token budgeting, and file logging; `tests/test_rag.py` strengthened
  with a grounding-citation no-fabrication test.

### Changed
- `VolleyballStrategyRuntime` now resolves settings live per-run (when not
  explicitly configured) so environment/flag changes propagate to the cached
  runtime singleton.
- `requirements.txt` / `pyproject.toml` add a `dev` extra for linting.

## [1.0.0] - 2026-08-10
### Added
- Initial production-grade build: modular skill-registry architecture with a
  chain-of-thought router, 7 specialist + 2 meta tools (offensive_system,
  serve_receive, blocking, defense, analytics, training, opponent, plan,
  guardrail), lifecycle hooks, structured logging, type-safe layered config,
  references knowledge base, JSON-schema assets, and full
  test/validate/evaluate harness. No placeholders.
- **RAG-grounded generation** (`tools/rag.py`): deterministic retriever that
  surfaces verbatim operational principles from `references/*.md` as a
  `grounding` block on every tool output (direct routing *and* `plan`
  orchestration), plus a top-level aggregate `grounding`.
- `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` - application-focused knowledge base
  (21 entries, >=20 distinct sources), each mapped to a methodology area and
  the concrete tool + logic it grounds.
- `tools/citations.py` - canonical citation registry; tools emit citations by
  reference, guaranteeing no fabricated sources. Citation-integrity validation
  in `scripts/validate.py` and the test suite.
- **Property-based testing** (`tests/test_properties.py`): Hypothesis-driven
  proofs of the MCDA model invariants and per-tool selection-consistency
  invariants. Seeded fuzz fallback when Hypothesis is absent.
- `scripts/run.py --output`, `scripts/evaluate.py --report` (markdown report).
- `LICENSE` (MIT), `CHANGELOG.md`, `CONTRIBUTING.md`, `docs/USAGE.md`,
  `Makefile`, `.github/workflows/ci.yml`.
- Canonical `SKILL.md` (registry doc + routing + execution protocol +
  guardrails).