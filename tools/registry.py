"""Tool registry - central catalog of tools available to the skill.

Tools register themselves here; the router queries the registry to resolve
which tool(s) handle a given request. The registry enforces name uniqueness
and exposes a manifest suitable for the ``assets/``/SKILL.md documentation.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from .base import Tool, ToolError


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ToolError(f"duplicate tool registration: {tool.name}")
        self._tools[tool.name] = tool

    def register_many(self, tools: Iterable[Tool]) -> None:
        for tool in tools:
            self.register(tool)

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def require(self, name: str) -> Tool:
        tool = self.get(name)
        if tool is None:
            raise ToolError(f"unknown tool: {name}")
        return tool

    def names(self) -> List[str]:
        return sorted(self._tools)

    def manifest(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "category": t.category,
                "requires_flags": list(t.requires_flags),
                "input_schema": t.input_schema,
                "output_schema": t.output_schema,
            }
            for t in self._tools.values()
        ]

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __iter__(self):
        return iter(self._tools.values())


def build_default_registry() -> ToolRegistry:
    """Construct the registry with all built-in specialist tools wired in."""
    from .tactics.offensive_system import OffensiveSystemTool
    from .tactics.serve_receive import ServeReceiveTool
    from .tactics.blocking import BlockingTool
    from .tactics.defense import DefenseTool
    from .tactics.analytics import AnalyticsTool
    from .tactics.training import TrainingTool
    from .tactics.opponent import OpponentTool
    from .meta.plan import PlanTool
    from .meta.guardrail import GuardrailTool

    registry = ToolRegistry()
    registry.register_many(
        [
            OffensiveSystemTool(),
            ServeReceiveTool(),
            BlockingTool(),
            DefenseTool(),
            AnalyticsTool(),
            TrainingTool(),
            OpponentTool(),
            PlanTool(),
            GuardrailTool(),
        ]
    )
    return registry
