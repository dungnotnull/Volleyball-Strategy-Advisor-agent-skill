---
name: volleyball-strategy-advisor
description: "A tactical volleyball strategy advisor skill supporting coaches, players, and analysts with volleyball tactical strategy: offensive-system design (5-1, 6-2, 4-2), serve-receive formations, blocking schemes (read vs commit), back-row defensive schemes, data-driven performance evaluation (side-out %, hitting efficiency, reception quality), opponent-tendency analysis, and periodized training-session design - grounded in established volleyball coaching science and match-analytics research."
---

# Volleyball Strategy Advisor - SKILL.md

A skill supporting coaches, players, and analysts with volleyball tactical
strategy: offensive-system design (5-1, 6-2, 4-2), serve-receive formations,
blocking schemes (read vs commit), back-row defensive schemes, data-driven
performance evaluation, opponent-tendency analysis, and periodized
training-session design, grounded in established volleyball coaching science
and match-analytics research.

This file is the canonical skill registry. It tells the agent **when** to
trigger the skill, **how** to reason, the **tool registry** and its
input/output contracts, the **execution protocol**, and the **guardrails**.

## 1. When to trigger

Trigger whenever the user's request matches this skill's domain, even without
exact keywords - infer intent from context:

- Design and evaluate offensive systems (5-1, 6-2, 4-2) for a roster profile.
- Design serve-receive formations and passing-strategy recommendations.
- Design blocking-scheme strategy (read blocking, commit blocking, hybrid).
- Design back-row defensive formations (perimeter, rotation, man-up).
- Apply performance-analytics metrics (side-out %, hitting efficiency,
  reception quality) to evaluate play.
- Analyze opponent tendencies (attack patterns, setter tendencies) and suggest
  exploitable adjustments.
- Design periodized training-session plans aligned with tactical objectives.
- Build a complete/multi-area game plan combining the above.

## 2. How to reason

1. **Ground answers in the knowledge base (RAG).** The runtime retrieves the
   top-k operational principles verbatim from `references/*.md` via the
   `RagRetriever` (`tools/rag.py`) and surfaces them as a `grounding` block on
   every tool output, so rationale is verifiable against the knowledge base
   rather than asserted. Citations are drawn from the canonical registry
   `tools/citations.py`; the citation-integrity validation
   (`scripts/validate.py`) guarantees no fabricated sources are emitted. Sources
   are `SECOND-BRAIN-KNOWLEDGE-PAPER.md` and `RESEARCH-PAPER-KNOWLEDGE-BRAIN.md`.
2. **Name the framework you use** - every tool rationale is prefixed with the
   explicit methodology (e.g. "Using a weighted MCDA scoring model over ...",
   "Applying periodization phase 'intensification' (week 2) ...",
   "Applying blocking-scheme theory (read vs commit) ..."). Never present a
   bare conclusion.
3. **Show the scoring** - tactical recommendations are produced via a weighted
   Multi-Criteria Decision Analysis (MCDA) model. Show criteria, weights, and
   per-option scores so the user can audit the reasoning.
4. **Use the templates** - match output structure to the tool's declared output
   schema (mirrored in `assets/schemas/`). Output is structured, consistent,
   and evaluable across sessions.
5. **Respect guardrails** - append the domain guardrails and disclaimer (see 6)
   to every response.
6. **Ask only when necessary** - proceed with a clearly-stated reasonable
   assumption rather than stalling on a clarifying question.

## 3. Skill registry - registration, resolution, execution, validation

The skill uses a **modular skill-registry pattern** with a **chain-of-thought
router**. Tools self-register into a `ToolRegistry` (`tools/registry.py`); a
`Router` (`tools/router.py`) selects the right tool(s) for a request; a runtime
(`tools/runner.py`) executes them, RAG-grounds them, validates contracts,
applies guardrails, and emits the structured result.

### 3.1 Registration

Each tool is a class subclassing `tools.base.Tool` with:
- `name` - unique registry key (e.g. `"offensive_system"`).
- `description` - human-readable purpose.
- `input_schema` / `output_schema` - JSON-schema dicts.
- `requires_flags` - feature flags that must be enabled.
- `run(payload, ctx) -> dict` - deterministic execution handler.

`build_default_registry()` wires all built-in tools. Custom tools register
via `registry.register(tool)`; duplicate names raise `ToolError`.

### 3.2 Available tools (registry manifest)

The live manifest is generated to `assets/registry-manifest.json` (run
`python scripts/generate_assets.py`). Summary:

| Tool | Category | Flag-gated | Purpose |
|---|---|---|---|
| `offensive_system` | tactics.offense | - | 5-1 / 6-2 / 4-2 system design for a roster. |
| `serve_receive` | tactics.offense | - | Serve-receive formations + passing strategy. |
| `blocking` | tactics.defense | - | Read vs commit blocking with trade-offs. |
| `defense` | tactics.defense | - | Back-row formations (perimeter/rotation/man-up). |
| `analytics` | tactics.analytics | `enable_metrics_evaluation` | Performance KPI evaluation (MCDA). |
| `training` | tactics.training | `enable_training_design` | Periodized training-session design. |
| `opponent` | tactics.opponent | `enable_opponent_analysis` | Opponent-tendency exploitable adjustments. |
| `plan` | meta | - | Orchestration fallback for multi-area requests. |
| `guardrail` | meta | - | Enforces domain guardrails + disclaimer. |

### 3.3 Resolution (routing)

The `Router` classifies a natural-language request via an explainable,
deterministic keyword + synonym scoring model (with an optional LLM override
via `tools/llm_adapter.py` when `VOLLEYBALL_USE_LLM_ROUTER=1` and an API key is
set). It then:

1. Applies **flag gating** - disabled flags zero-out gated tools.
2. Ranks tools by score and selects via an **adaptive threshold**
   (`score >= max(0.5, 0.30 * max_score)`, capped at `top_k=6`) so broad
   multi-area requests select multiple specialists.
3. **Prunes the meta `plan` tool** when >=2 specialists are selected
   (specialists already produce structured, guarded outputs per area).
4. **Falls back** to `plan` when nothing matches (if `enable_fallback_to_generic`).
5. Emits a **chain-of-thought trace** so the routing decision is auditable.

### 3.4 Execution

`VolleyballStrategyRuntime.run(request, roster_profile)`:

1. Fires lifecycle `pre_run` hooks; EventBus active.
2. Routes (or uses explicitly requested tools).
3. For each selected tool: `validate_input` -> `check_flags` -> `run` ->
   `validate_output` (if `strict_schema_validation`) -> emit `tool.completed`.
4. RAG-grounds each tool output with verbatim reference principles.
5. Wraps each output with the **Guardrail tool** (disclaimer + guardrails; strips
   citations when `include_citations` is off).
6. Applies **context-window management** (`tools/token_budget.py`): renders the
   result at the requested `output_mode` (full/compact/executive) and
   progressively compacts it to fit a `token_budget` if supplied - the
   recommendation is never changed, only how much evidence is surfaced.
7. Fires `post_run`; returns a structured `RunResult` (JSON-serialisable) with
   `output_mode` and `estimated_tokens`.

### 3.5 Validation

Input/output contracts are validated against JSON-schema subsets via
`config.schema.validate`. On violation a `ToolError` is raised and captured
per-tool - one bad tool never aborts the whole run (see
`assets/decision-flow.md` for the full fallback ladder). Citation integrity is
also validated: every `citations` entry must resolve to `tools/citations.py`'s
registry (itself sourced from the two knowledge files) - so the skill never
fabricates a source.

### 3.6 Input/Output JSON schemas

Each tool's `input_schema` and `output_schema` are mirrored as static files in
`assets/schemas/<tool>.json` (single-sourced from the live registry via
`scripts/generate_assets.py`). Example - `offensive_system` input:

```json
{
  "type": "object",
  "required": ["roster_profile"],
  "properties": {
    "roster_profile": {
      "type": "object",
      "required": ["setters_available", "setter_quality", "hitter_depth"],
      "properties": {
        "setters_available": {"type": "integer", "minimum": 1, "maximum": 3},
        "setter_quality": {"type": "string", "enum": ["low", "medium", "high"]},
        "hitter_depth": {"type": "string", "enum": ["low", "medium", "high"]},
        "attack_tempo": {"type": "string", "enum": ["slow", "medium", "fast"]},
        "team_level": {"type": "string", "enum": ["youth", "competitive", "elite"]}
      }
    },
    "preferred_system": {"type": "string", "enum": ["5-1", "6-2", "4-2", "any"]}
  }
}
```

See `assets/schemas/*.json` for the complete, current contracts.

### 3.7 RAG-grounded generation

The runtime augments every tool output with a `grounding` object:

```json
{
  "grounding": {
    "primary_reference": "offensive_system",
    "methodology": "Offensive-system theory (5-1 vs 6-2 vs 4-2 rotation systems)",
    "retrieved_principles": [
      {"principle": "<verbatim bullet from references/offensive_system.md>", "relevance": 0.27},
      ...
    ],
    "applied_checklist": ["Confirm setters available ...", "Choose the system ..."],
    "supporting_references": [{"reference": "serve_receive", "relevance": 0.09}],
    "source_citations": ["Selinger & Ackermann-Blount 1986 ..."],
    "grounding_note": "Recommendation grounded in references/offensive_system.md ..."
  }
}
```

`RagRetriever` maps each tool to its primary reference doc + a retrieval query,
scores the doc's extracted principle bullets by query term overlap, returns the
top-k verbatim, plus the applied checklist and supporting references. This is
deterministic (no LLM in the loop) so grounding is reproducible and testable
(`tests/test_rag.py` asserts no principle is fabricated).

## 4. Methodologies applied (per tool)

- **Offensive systems** - Offensive-system theory (5-1 vs 6-2 vs 4-2)
  (Selinger 1986; Kenny & Gregory 2016; Afonso et al. 2010; Castro, Souza &
  Mesquita 2011; Sheppard et al. 2009; USAV CAP 2020). -> `offensive_system`.
- **Serve receive** - Serve-receive formation and passing-efficiency analytics
  (Papadimitriou et al. 2004; Laios & Kioumourtzoglou 2010; USAV CAP 2020).
  -> `serve_receive`.
- **Blocking** - Blocking-scheme theory (read vs commit blocking)
  (Beal 1989; Palao, Santos & Urena 2007; Afonso et al. 2010; USAV CAP 2020).
  -> `blocking`.
- **Defense** - Back-row defensive-formation theory (perimeter / rotation /
  man-up) (Beal 1989; USAV CAP 2020; Mesquita, Marcelino & Afonso 2009).
  -> `defense`.
- **Analytics** - Side-out and point-scoring efficiency analytics via
  notational analysis + MCDA (Zetou et al. 2007; Fellingham et al. 2004;
  Palao et al. 2004; Castro et al. 2011; Mesquita & Cesar 2007).
  -> `analytics`.
- **Training** - Periodization theory (Bondarchuk 2007; Matveyev 1981) with
  volleyball physiological demands (Lidor & Ziv 2010; Sheppard et al. 2009)
  and motor learning (Laios & Kioumourtzoglou 2010). -> `training`.
- **Opponent** - Opponent-tendency notational analysis
  (Marcelino, Mesquita & Afonso 2008; Papadimitriou et al. 2004; Mesquita,
  Marcelino & Afonso 2009; Hughes & Franks 2004). -> `opponent`.

## 5. Running the skill

Programmatic (deterministic, no external calls):

```python
from tools.runner import advise
result = advise(
    "Design an offensive system for a two-setter roster with fast tempo",
    roster_profile={"setters_available": 2, "setter_quality": "high",
                    "hitter_depth": "high", "attack_tempo": "fast"},
    output_mode="compact",      # full | compact | executive
    token_budget=2000)          # optional: compact to fit a token budget
```

CLI:

```bash
python scripts/run.py "Build a complete game plan" \
  --profile scripts/examples/sample_profile.json
```

Validation, setup, and evaluation:

```bash
python scripts/setup.py        # validate env, regenerate assets, smoke test
python scripts/validate.py     # config + tool contracts + asset sync + references
python scripts/evaluate.py     # 5 tactical scenarios (Phase 5 test prompts)
python -m pytest tests/ -q     # unit + integration + property tests
```

## 6. Guardrails (applied to every response)

- Remain factual and grounded in named methodologies; avoid unsupported certainty.
- Where evidence is mixed or contested, state this explicitly rather than
  presenting one view as settled.
- Tactical recommendations are planning aids - confirm with match footage,
  scouting data, and player capability.
- Encourage professional consultation (qualified coaches, sports scientists,
  medical staff) where the topic genuinely warrants it.
- Respect safety considerations for jumping/landing, blocking penetration, and
  net/centre-line rules.
- Do not fabricate citations beyond `SECOND-BRAIN-KNOWLEDGE-PAPER.md`; flag
  unsourced claims.

**Disclaimer (auto-appended):** *This advisory output is grounded in
established volleyball coaching science and match-analytics research, but
remains a planning aid. Confirm recommendations against current match footage,
scouting data, squad capability, and referee interpretations, and consult
qualified coaching, sports-science, and medical professionals where decisions
carry injury, safety, or welfare implications.*

## 7. Tone

Professional, precise, and honest about uncertainty. Where the evidence base is
mixed or contested, say so rather than presenting one view as settled.

## 8. Project layout

```
volleyball-strategy-advisor/
+- SKILL.md                       # this file (canonical registry + protocol)
+- CLAUDE.md                      # agent operating instructions
+- README.md                      # project overview
+- PROJECT-detail.md              # functional/technical specification
+- SECOND-BRAIN-KNOWLEDGE-PAPER.md# curated research reading list
+- RESEARCH-PAPER-KNOWLEDGE-BRAIN.md# application-focused knowledge (papers->tool logic)
+- tools/citations.py            # canonical citation registry (no fabrication)
+- PROJECT-DEVELOPMENT-PHASE-TRACKING.md # phased build tracker (100% complete)
+- DEVELOPMENT-TRACKING.md        # agent memory / progress log
+- pyproject.toml, requirements.txt, .env.example, .gitignore
+- config/                        # type-safe Settings + schema validator + defaults.yaml
+- references/                    # 7 knowledge docs + prompt templates (RAG grounding)
+- assets/                        # JSON schemas + registry manifest + diagrams
+- hooks/                         # EventBus, LifecycleHooks, structured logging
+- tools/                         # registry, router, runner, llm_adapter, rag, tools/*
|   +- tactics/                   # offensive_system, serve_receive, blocking, defense,
|   |                             # analytics, training, opponent
|   +- meta/                       # plan (orchestration), guardrail
+- scripts/                       # run, validate, evaluate, setup, generate_assets, examples/
+- tests/                         # unit + integration + production + RAG + property tests
```

## 9. Out of scope / guardrails

General guardrails apply - remain factual, avoid unsupported certainty, and
encourage professional consultation where the topic genuinely warrants it. Do
not extend this skill into injury diagnosis, medical advice, or refereeing
interpretation beyond citing current safety and net/centre-line considerations.