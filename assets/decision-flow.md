# Decision Flow - Routing & Tool Selection

```
            +----------+
            | user request |
            +-----+----+
                  |
        +---------v---------+
        | Router.classify     |  (deterministic keyword/synonym scoring;
        |  OR LLM-adapter     |   optional LLM override if configured)
        +---------+----------+
                  | scores per tool
        +---------v---------+
        | flag gating         |  disabled flags -> score = 0
        | (analytics/training/|
        |  opponent)          |
        +---------+----------+
                  |
        +---------v---------+
        | adaptive threshold  |  keep tools with score >= max(0.5,
        | selection (cap top_k)|   0.30*max_score), capped at top_k=6
        +---------+----------+
                  |
        +---------v---------+
        | meta-tool pruning   |  if >=2 specialists selected, drop `plan`
        +---------+----------+
                  |
        +---------v---------+
        | any tool selected?  |
        +----+---------+-----+
          yes         no
            |          |
            |     +----v---------+  (if enable_fallback_to_generic)
            |     | fallback to plan |
            |     +----+---------+
            |          |
            +-----+----+
                  |
        +---------v---------+
        | for each tool:      |
        |  validate_input     |  -> ToolError on schema violation
        |  check_flags        |
        |  run()              |  -> ToolError propagated, isolated
        |  validate_output    |  (if strict_schema_validation)
        +---------+----------+
                  |
        +---------v---------+
        | RagRetriever ground |  attach verbatim reference principles
        +---------+----------+
                  |
        +---------v---------+
        | GuardrailTool wrap  |  append guardrails + disclaimer
        | (if enforce_guardrails)|
        +---------+----------+
                  |
        +---------v---------+
        | LifecycleHooks.post_run |
        | -> structured response  |
        +---------------------+
```

## Fallbacks (production-grade error handling)
- **Router LLM failure** - deterministic classifier used automatically.
- **Unknown tool in routing** - logged, skipped; remaining tools still run.
- **Tool execution error** - captured per-tool in `result.errors`; other
  tools unaffected; partial result returned.
- **Schema validation failure** - raised as `ToolError`; caught at runtime
  level so one bad tool does not abort the whole run.
- **Guardrail failure** - logged; raw tool output returned without wrap.
- **Disabled feature flags** - gated tools scored 0; flagged disabled tools
  raise `ToolError` only if explicitly invoked.