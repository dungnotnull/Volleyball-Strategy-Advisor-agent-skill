# PROJECT-detail.md - Volleyball Strategy Advisor

## 1. Problem Statement

A skill supporting coaches, players, and analysts with volleyball tactical
strategy: rotation/system design, serve-receive strategy, blocking schemes,
and data-driven performance evaluation, grounded in established volleyball
coaching science and match-analytics research.

## 2. Target Users

- **Coaches** (club, school, collegiate, national-team) designing offensive
  systems, serve-receive formations, blocking/defensive schemes, and
  periodized training plans.
- **Players** seeking to understand their role within a system/formation and
  the tactical reasoning behind it.
- **Analysts / video coordinators** evaluating performance KPIs and scouting
  opponent tendencies to inform in-match adjustments.

## 3. Functional Specification

### 3.1 Core Capabilities

- Design and evaluate offensive systems (5-1, 6-2, 4-2) for a given roster
  profile.
- Design serve-receive formations and passing-strategy recommendations.
- Design blocking and defensive-scheme strategy (read vs commit blocking;
  perimeter/rotation/man-up back-row defense).
- Apply performance-analytics metrics (side-out percentage, hitting efficiency,
  reception quality) to evaluate play.
- Analyze opponent tendencies (attack patterns, setter tendencies) and suggest
  exploitable adjustments.
- Design periodized training-session plans aligned with tactical objectives.

Each capability is implemented as a deterministic, JSON-schema-validated tool
in the modular skill registry (`tools/tactics/*`), routed by an explainable
chain-of-thought router, RAG-grounded in `references/`, and wrapped with domain
guardrails.

### 3.2 Key Methodologies & Frameworks Applied

- **Offensive system theory (5-1 vs 6-2 vs 4-2 rotation systems)** ->
  `offensive_system` tool.
- **Serve-receive formation and passing-efficiency analytics** ->
  `serve_receive` tool.
- **Blocking-scheme theory (read vs. commit blocking)** -> `blocking` tool.
- **Back-row defensive-formation theory (perimeter / rotation / man-up)** ->
  `defense` tool.
- **Side-out and point-scoring efficiency analytics (sabermetrics-style
  volleyball analytics)** -> `analytics` tool.
- **Periodization theory (Bondarchuk/Matveyev) applied to volleyball training
  design** -> `training` tool.
- **Opponent-tendency notational analysis** -> `opponent` tool.

Each framework is operationalized as a concrete, weighted Multi-Criteria
Decision Analysis (MCDA) model inside the relevant tool, with named criteria,
weights, and per-option scores, plus a RAG-grounded `grounding` block and
canonical citations.

### 3.3 Expected Input

A natural-language tactical request plus an optional roster/profile object.
Example prompts (also exercised in `scripts/evaluate.py`):

- "Design an offensive system for a two-setter roster with high setter quality
  and deep hitters, fast tempo."
- "Design a serve-receive formation against a float-serving opponent with elite
  passers."
- "Recommend a blocking scheme against a fast-tempo opponent with a predictable
  setter."
- "Evaluate our performance with side-out percentage, hitting efficiency and
  reception quality at elite level."
- "Build a complete game plan: offense, serve receive, blocking, defense and
  opponent analysis."

Roster/profile keys map to each tool's `input_schema` (see
`scripts/examples/sample_profile.json` and `assets/schemas/*.json`).

### 3.4 Expected Output Format

A structured, JSON-serialisable `RunResult` containing, per routed tool:

- the recommended option (e.g. `recommended_system`, `recommended_formation`,
  `recommended_scheme`) and a `system_config` / `formation_config` /
  `scheme_config` object;
- a `scoring` object (`method: "weighted MCDA"`, `weights`, `options` with
  per-option scores, `best_band`);
- a methodology-named `rationale`;
- a `citations` list (all resolving to `tools/citations.py`);
- a RAG `grounding` block (verbatim reference principles + applied checklist +
  supporting references + source citations);
- `guardrails` and a `disclaimer` appended by the guardrail tool;
- a top-level `chain_of_thought` routing trace and aggregate `grounding`.

This structured format is consistent and auditable across repeated runs on
similar inputs (per the success criteria in 6).

## 4. Out of Scope / Guardrails

General guardrails apply - remain factual, avoid unsupported certainty, and
encourage professional consultation where the topic genuinely warrants it. Do
not extend this skill into injury diagnosis, medical advice, or refereeing
interpretation beyond citing current safety and net/centre-line considerations.
Tactical recommendations are planning aids; confirm with match footage,
scouting data, and squad capability.

## 5. Knowledge Base Dependency

This skill's reasoning quality depends on the research foundations catalogued
in `SECOND-BRAIN-KNOWLEDGE-PAPER.md` and applied in
`RESEARCH-PAPER-KNOWLEDGE-BRAIN.md`. The operational principles are extracted
into concrete `references/*.md` files (one per methodology) and surfaced
verbatim via the RAG retriever, rather than left as a flat reading list.

## 6. Success Criteria

- Output correctly applies the named methodologies rather than generic
  reasoning. (Verified: every tool rationale names its framework; every
  recommendation is produced by a weighted MCDA model.)
- Output is well-structured and consistent across repeated runs on similar
  inputs. (Verified: deterministic tools + property-based determinism tests.)
- Domain-appropriate guardrails/disclaimers are respected in every response.
  (Verified: guardrail tool wraps every output; `scripts/validate.py` + tests.)
- Test prompts (see `PROJECT-DEVELOPMENT-PHASE-TRACKING.md`, Phase 5) produce
  outputs a subject-matter-competent reviewer would rate as sound. (Verified:
  `scripts/evaluate.py` - 5/5 scenarios pass methodology-naming, guardrail,
  chain-of-thought, and RAG-grounding checks.)