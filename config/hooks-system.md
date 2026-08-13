# Hooks System - Volleyball Strategy Advisor

The skill uses three hook primitives (in ``hooks/``) for lifecycle management,
state synchronisation, and event emission:

## EventBus (hooks/events.py)
In-process pub/sub. Tools emit events (e.g. ``tool.completed``); subscribers
react. Subscriber errors are isolated so a faulty listener never breaks the
main execution path. Wildcard ``"*"`` subscribers receive every event.

## LifecycleHooks (hooks/lifecycle.py)
Ordered hook points fired by the runtime:
- ``pre_run(ctx)`` - before tool dispatch.
- ``post_run(ctx, result)`` - after a successful run.
- ``on_error(ctx, exc)`` - when a tool or router fails.
- ``on_event(event, payload, ctx)`` - for any emitted event (auto-subscribed
  to the EventBus wildcard channel).

Default hooks (``default_hooks``) wire structured start/end/error logging.

## Logging (hooks/logging_utils.py)
Structured JSON-line logging: one JSON object per record
(``ts, level, logger, message`` + contextual fields like ``request_id``,
``tool``, ``event``, ``elapsed_ms``). Falls back to plain stdlib formatting
when ``flags.enable_structured_logging`` is disabled.

## Adding a hook
```python
from hooks.lifecycle import LifecycleHooks
def my_hook(ctx):
    ctx.log(20, "custom.pre_run", extra="x")
runtime.hooks.pre_run(my_hook)
```
Hooks are best-effort: a raising hook is logged and skipped, never propagated.