"""Structured JSON-line logging helper.

Emits one JSON object per log record so logs are machine-parsable in
production. Falls back to plain stdlib formatting if configuration disables
structured logging (see ``flags.enable_structured_logging``).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import get_settings


_CONFIGURED = False


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("request_id", "tool", "event", "elapsed_ms", "error"):
            if key in record.__dict__:
                payload[key] = record.__dict__[key]
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    settings = get_settings()
    root = logging.getLogger("volleyball")
    if root.handlers:
        for _h in root.handlers:
            try:
                _h.close()
            except Exception:  # pragma: no cover - best-effort
                pass
        root.handlers.clear()
    handler = logging.StreamHandler(sys.stderr)
    if settings.flags.enable_structured_logging:
        handler.setFormatter(JSONFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(handler)
    # Optional file logging for production observability. Activated when
    # VOLLEYBALL_FILE_LOGGING=true (writes to .logs/) or VOLLEYBALL_LOG_FILE
    # points at an explicit path. JSON-line format for machine parsing.
    file_path = _resolve_log_file_path()
    if file_path is not None:
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(file_path, encoding="utf-8")
            file_handler.setFormatter(JSONFormatter())
            root.addHandler(file_handler)
        except OSError:
            # File logging is best-effort; never break the run over it.
            pass
    root.setLevel(settings.log_level)
    _CONFIGURED = True


def get_logger(name: str = "volleyball") -> logging.Logger:
    if not _CONFIGURED:
        configure_logging()
    return logging.getLogger(name)


def _resolve_log_file_path() -> "Path | None":
    """Resolve the optional structured log file path from the environment."""
    env = os.environ
    explicit = env.get("VOLLEYBALL_LOG_FILE")
    if explicit:
        return Path(explicit)
    if env.get("VOLLEYBALL_FILE_LOGGING", "").lower() in {"1", "true", "yes", "on"}:
        from config.settings import get_settings as _gset

        root_dir = _gset().paths.root
        stamp = datetime.now().strftime("%Y%m%d")
        return root_dir / ".logs" / f"volleyball_{stamp}.jsonl"
    return None
