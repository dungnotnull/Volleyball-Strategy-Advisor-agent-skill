"""In-process pub/sub event bus for tool and hook decoupling.

Subscribers receive (event_name, payload, ctx). Errors in subscribers are
isolated so a faulty listener never breaks the main execution path.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Callable, Dict, List

_logger = logging.getLogger("volleyball.events")


class EventBus:
    def __init__(self) -> None:
        self._subscribers: Dict[str, List[Callable[[str, Dict[str, Any], Any], None]]] = (
            defaultdict(list)
        )

    def subscribe(self, event: str, handler: Callable[[str, Dict[str, Any], Any], None]) -> None:
        self._subscribers[event].append(handler)

    def unsubscribe(self, event: str, handler: Callable[..., None]) -> None:
        if handler in self._subscribers.get(event, []):
            self._subscribers[event].remove(handler)

    def publish(self, event: str, payload: Dict[str, Any], ctx: Any) -> None:
        for handler in list(self._subscribers.get(event, [])):
            try:
                handler(event, payload, ctx)
            except Exception as exc:  # pragma: no cover - isolate listener faults
                _logger.warning("event %s handler %r failed: %s", event, handler, exc)
        for handler in list(self._subscribers.get("*", [])):
            try:
                handler(event, payload, ctx)
            except Exception as exc:  # pragma: no cover
                _logger.warning("wildcard handler %r failed: %s", handler, exc)
