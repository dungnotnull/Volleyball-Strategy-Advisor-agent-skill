"""Hooks package - lifecycle management, state synchronisation, event emission,
and structured logging for the Volleyball Strategy Advisor skill.

Public API:
    EventBus         pub/sub event bus for tool/hook decoupling
    LifecycleHooks   hook manager firing pre_run/post_run/on_error/on_event
    Logger           structured JSON-line logger
"""

from .events import EventBus
from .lifecycle import LifecycleHooks
from .logging_utils import get_logger, configure_logging

__all__ = ["EventBus", "LifecycleHooks", "get_logger", "configure_logging"]
