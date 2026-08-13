# Contributing to Volleyball Strategy Advisor

Thank you for your interest in improving the Volleyball Strategy Advisor skill.
This is a research-grounded tactical-analysis tool; please keep contributions
**evidence-based, auditable, and guardrail-respecting**.

## Ground rules
- **No fabricated citations.** Any new tactical claim must cite a source already
  in `SECOND-BRAIN-KNOWLEDGE-PAPER.md` or `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md`.
  Add new sources there first, then reference them from a tool via
  `tools/citations.py`.
- **No placeholders, stubs, or TODOs.** All code must be real and functional.
- **Name the methodology.** Tactical logic must use an explicit, named framework
  (the tools use a weighted MCDA model) so outputs stay auditable.
- **Respect guardrails.** Never silently drop the domain guardrails or
  disclaimer (see `SKILL.md` 6).

## Development workflow
```bash
python -m pip install -e ".[all]"        # optional extras (yaml, openai, pytest, hypothesis)
python scripts/setup.py                  # env check + asset regen + smoke test
python scripts/validate.py               # config + tool contracts + citation integrity
python scripts/evaluate.py --report eval.md
python -m pytest tests/ -q               # 49 tests (core + production + RAG + property-based)
```

## Adding a new specialist tool
1. Create `tools/tactics/<area>.py` subclassing `tools.base.Tool` with
   `name`, `description`, `input_schema`, `output_schema`, and a `run()`.
2. Register it in `tools/registry.build_default_registry()`.
3. Add intent signatures to `tools/router._INTENT_SIGNATURES` (and flag-gating
   in `_FLAG_GATE` if gated).
4. Add a `references/<area>.md` distilling the operational findings.
5. Add an entry to `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md` and a
   `tools/citations.py` key; cite it from the tool's `citations`.
6. Add the tool to `tools/rag.TOOL_GROUNDING_MAP`.
7. Run `python scripts/generate_assets.py` to regenerate schemas + manifest.
8. Run `python scripts/validate.py` and `python -m pytest tests/ -q` - must be
   ALL GREEN.

## Adding a test prompt / scenario
Add an entry to `SCENARIOS` in `scripts/evaluate.py` with `expect_tools` and run
`python scripts/evaluate.py --report <path>`.

## Style
- Python 3.9+, stdlib-first (zero hard runtime deps).
- Type hints throughout; dataclasses for config/context.
- Structured JSON-line logging (`hooks/logging_utils.py`).

## Reporting issues
Open an issue with: the request, the roster profile, the observed output, and
the expected behaviour. Attach the JSON from
`python scripts/run.py "<request>" --profile <profile.json> --output out.json`.