"""Lifecycle hook manager.

Hook points:
    pre_run(ctx)             fires before tool dispatch
    post_run(ctx, result)    fires after a successful run
    on_error(ctx, exc)       fires when a tool or router fails
    on_event(event, payload, ctx)  fires for any emitted event

Hooks are registered as ordered callables and executed best-effort.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, List, Optional

from .events import EventBus

_logger = logging.getLogger("volleyball.lifecycle")


class LifecycleHooks:
    def __init__(self, bus: Optional[EventBus] = None) -> None:
        self.bus = bus or EventBus()
        self._pre: List[Callable[..., None]] = []
        self._post: List[Callable[..., None]] = []
        self._error: List[Callable[..., None]] = []
        self._on_event: List[Callable[..., None]] = []

    def pre_run(self, hook: Callable[..., None]) -> None:
        self._pre.append(hook)

    def post_run(self, hook: Callable[..., None]) -> None:
        self._post.append(hook)

    def on_error(self, hook: Callable[..., None]) -> None:
        self._error.append(hook)

    def on_event(self, hook: Callable[..., None]) -> None:
        self._on_event.append(hook)
        self.bus.subscribe("*", hook)

    def fire_pre_run(self, ctx: Any) -> None:
        for hook in self._pre:
            self._safe(hook, "pre_run", ctx)

    def fire_post_run(self, ctx: Any, result: Any) -> None:
        for hook in self._post:
            self._safe(hook, "post_run", ctx, result)

    def fire_error(self, ctx: Any, exc: BaseException) -> None:
        for hook in self._error:
            self._safe(hook, "on_error", ctx, exc)

    @staticmethod
    def _safe(hook: Callable[..., None], point: str, *args: Any) -> None:
        try:
            hook(*args)
        except Exception as exc:  # pragma: no cover - isolate hook faults
            _logger.warning("lifecycle hook %s (%r) failed: %s", point, hook, exc)


def default_hooks(hooks: LifecycleHooks) -> LifecycleHooks:
    """Wire sensible default logging/metric hooks onto a LifecycleHooks."""

    def _log_pre(ctx: Any) -> None:
        _logger.info("run.start request_id=%s", getattr(ctx, "request_id", "?"))

    def _log_post(ctx: Any, result: Any) -> None:
        _logger.info("run.end request_id=%s", getattr(ctx, "request_id", "?"))

    def _log_error(ctx: Any, exc: BaseException) -> None:
        _logger.error("run.error request_id=%s err=%s", getattr(ctx, "request_id", "?"), exc)

    hooks.pre_run(_log_pre)
    hooks.post_run(_log_post)
    hooks.on_error(_log_error)
    return hooks
