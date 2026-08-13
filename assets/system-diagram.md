# System Diagram - Volleyball Strategy Advisor

```
                          +----------------------------------------+
                          |               SKILL.md                 |
                          |  (registry doc + routing + execution   |
                          |   protocol + guardrails - the canonical |
                          |   agent instructions)                  |
                          +-------------------+--------------------+
                                              | trigger
                                              v
   +----------------------------------------------------------------------+
   |                  VolleyballStrategyRuntime (tools/runner.py)         |
   |                                                                      |
   |  request --> Router (tools/router.py) --> ToolRegistry               |
   |              |  chain-of-thought trace        |                      |
   |              |  adaptive threshold + flag      | resolve             |
   |              |  gating + LLM-adapter (opt.)     v                     |
   |              v                            specialist tools           |
   |        RoutingDecision            (offensive_system, serve_receive,  |
   |                                       blocking, defense,            |
   |                                       analytics, training,          |
   |                                       opponent)                     |
   |                  |                  + meta tools (plan, guardrail)   |
   |                  v                                                     |
   |           ToolContext (settings, ReferencesLoader, EventBus, log)    |
   |                  |                                                     |
   |                  v                                                     |
   |           RagRetriever (verbatim grounding from references/)          |
   |                  |                                                     |
   |                  v                                                     |
   |           LifecycleHooks (pre_run / post_run / on_error / on_event)  |
   |                  |                                                     |
   |                  v                                                     |
   |           GuardrailTool wraps every output (disclaimer + guardrails)  |
   +----------------------------------------------------------------------+
        |                  |                       |
        v                  v                       v
  references/         config/                  assets/
  (7 knowledge docs +  (type-safe Settings,    (JSON schemas +
   prompt templates)    schema validator,        registry manifest +
                         feature flags)           this diagram)
```

## Component responsibilities
- **SKILL.md** - agent-facing instructions: when to trigger, how to reason,
  the tool registry, execution protocol, and guardrails.
- **Runtime** - orchestrates routing -> tools -> RAG-ground -> guard -> response.
- **Router** - explainable, deterministic intent classifier with optional
  LLM override; emits a chain-of-thought trace; flag-gated and adaptive.
- **ToolRegistry** - central catalog; enforces uniqueness; emits manifest.
- **Tools** - 7 specialist + 2 meta tools, each with input/output JSON
  schemas and a deterministic `run()` handler grounded in `references/`.
- **ToolContext** - per-request state: settings, references, event bus,
  request id, trace.
- **RagRetriever** - deterministic retriever surfacing verbatim operational
  principles from `references/*.md` as a `grounding` block on every output.
- **Hooks** - EventBus (pub/sub), LifecycleHooks (pre/post/error/event),
  structured JSON logging.
- **Config** - layered (defaults.yaml -> local.yaml -> VOLLEYBALL_* env),
  validated.
- **References** - operational principles extracted from the knowledge base,
  one doc per methodology.
- **Assets** - static JSON schemas + manifest + diagram (single-sourced via
  `scripts/generate_assets.py`).

## Execution protocol (per request)
1. Trigger -> Runtime.run(request, roster_profile).
2. Lifecycle `pre_run` fires; EventBus live.
3. Router routes (deterministic, or LLM if `VOLLEYBALL_USE_LLM_ROUTER` + key set).
4. Flag-gated, adaptive threshold selects tool(s); meta `plan` dropped when
   >=2 specialists selected; fallback to `plan` when nothing matches.
5. For each tool: validate input (schema) -> check feature flags -> run ->
   validate output (schema, if strict) -> emit `tool.completed`.
6. RAG retriever grounds each output with verbatim reference principles.
7. Guardrail tool wraps each output with domain guardrails + disclaimer.
8. Lifecycle `post_run` fires; structured JSON result returned.
9. On any failure: `on_error` hook, error recorded, partial result returned.