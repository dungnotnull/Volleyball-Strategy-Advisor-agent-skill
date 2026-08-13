"""Tool package for the Volleyball Strategy Advisor skill.

Each tool is a self-contained module exposing a ``Tool`` object with:
    - ``name``: registry key
    - ``description``: human-readable purpose
    - ``input_schema`` / ``output_schema``: JSON-schema dicts (mirrored in assets)
    - ``run(payload: dict, ctx) -> dict``: deterministic execution handler

The registry (``registry.py``) wires tools together, and ``router.py`` performs
chain-of-thought routing to select the right tool(s) for a request. ``runner.py``
provides the end-to-end runtime + ``advise()`` convenience entry point.
"""

from .base import Tool, ToolContext, ToolError
from .registry import ToolRegistry, build_default_registry
from .router import Router
from .runner import VolleyballStrategyRuntime, RunResult, get_runtime, advise

__all__ = [
    "Tool",
    "ToolContext",
    "ToolError",
    "ToolRegistry",
    "build_default_registry",
    "Router",
    "VolleyballStrategyRuntime",
    "RunResult",
    "get_runtime",
    "advise",
]
