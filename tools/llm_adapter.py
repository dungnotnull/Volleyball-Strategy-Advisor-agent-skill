"""Optional LLM adapter for the router's intent classifier.

The skill is fully functional with the deterministic rule-based classifier in
``router.Router.classify``. This adapter lets an operator plug a real LLM in to
improve intent disambiguation on ambiguous prompts - with production-grade
error handling: timeout, bounded retries with exponential backoff, and
graceful fallback to the deterministic classifier on any failure.

The adapter performs lazy imports so the skill runs with zero external
dependencies when no LLM is configured. Set ``VOLLEYBALL_LLM_MODEL`` /
``VOLLEYBALL_LLM_PROVIDER`` and provide an API key via the provider's standard
env variable to activate it.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional

from config.settings import get_settings

_logger = logging.getLogger("volleyball.llm")

_SYSTEM_PROMPT = (
    "You are an intent router for a volleyball strategy skill. Given a user "
    "request and a list of available tool names, return ONLY a JSON object "
    "mapping each tool name to a confidence score between 0 and 1. Tools: {tools}."
)


class LLMUnavailableError(RuntimeError):
    """Raised when no LLM backend can be constructed (no provider / no key)."""


def _retry(fn, *, max_retries: int, backoff_base: float):
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - we retry any transient failure
            last_exc = exc
            if attempt == max_retries:
                break
            sleep_s = backoff_base**attempt
            _logger.warning(
                "LLM call failed (attempt %s/%s): %s; retrying in %.2fs",
                attempt + 1,
                max_retries,
                exc,
                sleep_s,
            )
            time.sleep(sleep_s)
    raise last_exc  # type: ignore[misc]


def build_openai_classifier():
    """Return a callable ``classifier(request, tool_names) -> {tool: score}``.

    Raises ``LLMUnavailableError`` if the ``openai`` package or an API key is
    missing - callers must fall back to the deterministic classifier.
    """
    try:
        import openai  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise LLMUnavailableError(f"openai package unavailable: {exc}") from exc

    settings = get_settings()
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise LLMUnavailableError("OPENAI_API_KEY not set")

    client = openai.OpenAI(api_key=api_key)  # type: ignore[attr-defined]

    def classify(request: str, tool_names: List[str]) -> Dict[str, float]:
        prompt = _SYSTEM_PROMPT.format(tools=", ".join(tool_names))
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": request},
        ]

        def _call() -> Dict[str, float]:
            resp = client.chat.completions.create(
                model=settings.llm.model,
                messages=messages,
                temperature=settings.llm.temperature,
                max_tokens=256,
                timeout=settings.llm.timeout_seconds,
                response_format={"type": "json_object"},
            )
            content = resp.choices[0].message.content or "{}"
            import json

            parsed = json.loads(content)
            return {k: float(v) for k, v in parsed.items() if isinstance(v, (int, float))}

        return _retry(
            _call,
            max_retries=settings.llm.max_retries,
            backoff_base=settings.llm.retry_backoff_base,
        )

    return classify


def get_optional_llm_classifier():
    """Return an LLM classifier or ``None`` if unavailable.

    Never raises - failure to construct an LLM simply means the deterministic
    classifier is used. This is the production-grade graceful fallback.
    """
    if os.environ.get("VOLLEYBALL_USE_LLM_ROUTER", "").lower() not in {"1", "true", "yes"}:
        return None
    try:
        return build_openai_classifier()
    except LLMUnavailableError as exc:
        _logger.info("LLM router disabled (%s); using deterministic classifier.", exc)
        return None


def call_llm_json(
    messages: List[Dict[str, str]], *, max_tokens: int = 1024, temperature: Optional[float] = None
) -> Dict[str, Any]:
    """Call the configured LLM and parse a JSON object response.

    Uses ``VOLLEYBALL_LLM_MODEL`` + ``OPENAI_API_KEY``. Raises
    ``LLMUnavailableError`` if the openai package or API key is missing, and
    retries transient failures with exponential backoff (``max_retries`` /
    ``retry_backoff_base`` from settings). Callers should catch
    ``LLMUnavailableError``/``Exception`` and fall back gracefully.
    """
    try:
        import openai  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise LLMUnavailableError(f"openai package unavailable: {exc}") from exc

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise LLMUnavailableError("OPENAI_API_KEY not set")

    settings = get_settings()
    client = openai.OpenAI(api_key=api_key)  # type: ignore[attr-defined]
    temp = settings.llm.temperature if temperature is None else temperature

    def _call() -> Dict[str, Any]:
        import json

        resp = client.chat.completions.create(
            model=settings.llm.model,
            messages=messages,
            temperature=temp,
            max_tokens=max_tokens,
            timeout=settings.llm.timeout_seconds,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)

    return _retry(
        _call, max_retries=settings.llm.max_retries, backoff_base=settings.llm.retry_backoff_base
    )
