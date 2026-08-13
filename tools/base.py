"""Base abstractions for skill tools.

A ``Tool`` is a pure, side-effect-free-by-default callable with a declared
JSON-schema contract. ``ToolContext`` carries the request-level state the
handlers read from (settings, references loader, event bus, logger).
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from config.settings import Settings, get_settings
from config.schema import validate, ValidationError

_logger = logging.getLogger("volleyball.tools")


class ToolError(Exception):
    """Raised when a tool fails its own contract or input validation."""


@dataclass
class ToolContext:
    """Per-request execution context shared across tools."""

    settings: Settings = field(default_factory=get_settings)
    references: "ReferencesLoader" = field(default=None)  # type: ignore  # noqa: F821
    events: "EventBus" = field(default=None)  # type: ignore  # noqa: F821
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    started_at: float = field(default_factory=time.time)
    trace: List[Dict[str, Any]] = field(default_factory=list)

    def log(self, level: int, message: str, **fields: Any) -> None:
        extra = {"request_id": self.request_id, **fields}
        _logger.log(level, message, extra=extra)
        self.trace.append({"level": level, "message": message, "fields": fields})

    def emit(self, event: str, payload: Optional[Dict[str, Any]] = None) -> None:
        if self.events is not None:
            self.events.publish(event, payload or {}, self)


class Tool:
    """Base class for all skill tools. Subclasses set metadata and implement run."""

    name: str = ""
    description: str = ""
    input_schema: Dict[str, Any] = {}
    output_schema: Dict[str, Any] = {}
    requires_flags: List[str] = []
    category: str = "general"

    def __init__(self) -> None:
        if not self.name:
            raise ToolError(f"Tool {type(self).__name__} missing a name")

    def validate_input(self, payload: Dict[str, Any]) -> None:
        try:
            validate(payload, self.input_schema)
        except ValidationError as exc:
            raise ToolError(f"[{self.name}] invalid input: {exc}") from exc

    def validate_output(self, result: Dict[str, Any]) -> None:
        if not self.output_schema:
            return
        try:
            validate(result, self.output_schema)
        except ValidationError as exc:
            raise ToolError(f"[{self.name}] invalid output: {exc}") from exc

    def check_flags(self, ctx: ToolContext) -> None:
        for flag in self.requires_flags:
            if not getattr(ctx.settings.flags, flag, False):
                raise ToolError(f"[{self.name}] required feature flag '{flag}' is disabled")

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        raise NotImplementedError

    def __call__(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        self.validate_input(payload)
        self.check_flags(ctx)
        started = time.time()
        ctx.log(logging.INFO, "tool.start", tool=self.name)
        try:
            result = self.run(payload, ctx)
        except ToolError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            ctx.log(logging.ERROR, "tool.error", tool=self.name, error=str(exc))
            raise ToolError(f"[{self.name}] execution failed: {exc}") from exc
        elapsed_ms = int((time.time() - started) * 1000)
        if ctx.settings.flags.strict_schema_validation:
            self.validate_output(result)
        ctx.log(logging.INFO, "tool.end", tool=self.name, elapsed_ms=elapsed_ms)
        ctx.emit("tool.completed", {"tool": self.name, "elapsed_ms": elapsed_ms})
        return result


def tool_from_callable(
    name: str,
    description: str,
    input_schema: Dict[str, Any],
    handler: Callable[[Dict[str, Any], ToolContext], Dict[str, Any]],
    output_schema: Optional[Dict[str, Any]] = None,
    category: str = "general",
    requires_flags: Optional[List[str]] = None,
) -> Tool:
    """Dynamically build a Tool from a plain callable (for adapters/scripts)."""

    class _CallableTool(Tool):
        pass

    _CallableTool.name = name
    _CallableTool.description = description
    _CallableTool.input_schema = input_schema
    _CallableTool.output_schema = output_schema or {}
    _CallableTool.category = category
    _CallableTool.requires_flags = requires_flags or []
    _CallableTool.run = lambda self, payload, ctx: handler(payload, ctx)  # type: ignore
    return _CallableTool()
