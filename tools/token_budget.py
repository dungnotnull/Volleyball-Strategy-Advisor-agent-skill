"""Context-window / token-budget management for the Volleyball Strategy Advisor.

The runtime can emit very large structured results (full MCDA option tables,
verbatim RAG principles, per-tool citations, guardrails). In production an
orchestrating agent has a finite context window, so this module provides:

  * ``estimate_tokens``  - a dependency-free token estimator (~4 chars/token,
    a common rule-of-thumb used by tokenisers for Latin text).
  * ``OutputMode``      - full / compact / executive rendering modes.
  * ``compact_result``  - progressively reduces a ``RunResult`` dict across
    modes until it fits a ``token_budget`` (if given), trimming per-section
    option lists, grounding principles, citations, and rationale length.

This is deterministic and side-effect-free; it never changes the underlying
recommendation - only how much of the supporting evidence is surfaced.
"""

from __future__ import annotations

import json
from enum import Enum
from typing import Any, Dict, List, Optional


class OutputMode(str, Enum):
    FULL = "full"
    COMPACT = "compact"
    EXECUTIVE = "executive"


# Heuristic: ~4 characters per token for English/prose+JSON mixed content.
_CHARS_PER_TOKEN = 4.0


def estimate_tokens(payload: Any) -> int:
    """Estimate the token cost of a JSON-serialisable payload."""
    try:
        text = json.dumps(payload, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(payload)
    return max(1, int(round(len(text) / _CHARS_PER_TOKEN)))


def _first_sentence(text: str) -> str:
    if not text:
        return text
    for sep in (". ", "! ", "? "):
        idx = text.find(sep)
        if idx != -1:
            return text[: idx + 1].strip()
    return text.strip()


def _trim_options(options: List[Dict[str, Any]], k: int) -> List[Dict[str, Any]]:
    return [{"label": o.get("label"), "score": o.get("score")} for o in options[:k]]


def _compact_section(section: Dict[str, Any]) -> Dict[str, Any]:
    """Reduce a single tool section to the decision + minimal evidence."""
    out: Dict[str, Any] = {}
    for key in (
        "recommended_system",
        "recommended_formation",
        "recommended_scheme",
        "strategy",
        "performance_score",
    ):
        if key in section:
            out[key] = section[key]
    scoring = section.get("scoring")
    if isinstance(scoring, dict):
        out["scoring"] = {
            "method": scoring.get("method"),
            "weights": scoring.get("weights"),
            "best_band": scoring.get("best_band"),
            "options": _trim_options(scoring.get("options", []), 3),
        }
    if "methodology" in section:
        out["methodology"] = section["methodology"]
    if "rationale" in section:
        out["rationale"] = _first_sentence(str(section["rationale"]))
    if "citations" in section:
        out["citations"] = list(section["citations"])[:3]
    g = section.get("grounding")
    if isinstance(g, dict):
        out["grounding"] = {
            "primary_reference": g.get("primary_reference"),
            "methodology": g.get("methodology"),
            "retrieved_principles": g.get("retrieved_principles", [])[:1],
            "applied_checklist": g.get("applied_checklist", [])[:2],
        }
    if "guardrails" in section:
        out["guardrails"] = list(section["guardrails"])[:2]
    if "disclaimer" in section:
        out["disclaimer"] = section["disclaimer"]
    # Carry simple decision-support fields (config, findings, trade_offs summary).
    if "system_config" in section:
        out["system_config"] = section["system_config"]
    if "formation_config" in section:
        out["formation_config"] = section["formation_config"]
    if "scheme_config" in section:
        out["scheme_config"] = section["scheme_config"]
    findings = section.get("findings")
    if isinstance(findings, list):
        out["findings"] = [
            {"metric": f.get("metric"), "action": f.get("action")} for f in findings[:3]
        ]
    return out


def _executive_section(section: Dict[str, Any]) -> Dict[str, Any]:
    """Reduce a section to the bare decision + band + one-line rationale."""
    out: Dict[str, Any] = {}
    for key in (
        "recommended_system",
        "recommended_formation",
        "recommended_scheme",
        "strategy",
        "performance_score",
    ):
        if key in section:
            out[key] = section[key]
    scoring = section.get("scoring")
    if isinstance(scoring, dict):
        out["best_band"] = scoring.get("best_band")
    if "methodology" in section:
        out["methodology"] = section["methodology"]
    if "rationale" in section:
        out["rationale"] = _first_sentence(str(section["rationale"]))
    findings = section.get("findings")
    if isinstance(findings, list) and findings:
        out["top_finding"] = findings[0]
    if "disclaimer" in section:
        out["disclaimer"] = section["disclaimer"]
    return out


def _apply_mode(result: Dict[str, Any], mode: OutputMode) -> Dict[str, Any]:
    if mode == OutputMode.FULL:
        return result
    compacted = dict(result)
    sections = compacted.get("sections", {})
    if mode == OutputMode.COMPACT:
        compacted["sections"] = {k: _compact_section(v) for k, v in sections.items()}
        compacted["guardrails"] = list(compacted.get("guardrails", []))[:2]
        # Trim the routing chain-of-thought to the final selection line.
        cot = compacted.get("chain_of_thought", [])
        compacted["chain_of_thought"] = cot[-1:] if cot else []
    elif mode == OutputMode.EXECUTIVE:
        compacted["sections"] = {k: _executive_section(v) for k, v in sections.items()}
        compacted["guardrails"] = []
        compacted["chain_of_thought"] = []
        compacted.pop("grounding", None)
        compacted.pop("routing", None)
    return compacted


def compact_result(
    result: Dict[str, Any],
    mode: OutputMode = OutputMode.FULL,
    token_budget: Optional[int] = None,
) -> Dict[str, Any]:
    """Render ``result`` at the requested mode, optionally fitting a token budget.

    If ``token_budget`` is set, progressively downgrade full -> compact ->
    executive until the estimated tokens fit (executive is the floor).
    """
    if token_budget is None or token_budget <= 0:
        rendered = _apply_mode(result, mode)
        rendered["output_mode"] = mode.value
        rendered["estimated_tokens"] = estimate_tokens(rendered)
        return rendered

    # Try the requested mode first, then progressively downgrade.
    for try_mode in (mode, OutputMode.COMPACT, OutputMode.EXECUTIVE):
        rendered = _apply_mode(result, try_mode)
        cost = estimate_tokens(rendered)
        if cost <= token_budget:
            rendered["output_mode"] = try_mode.value
            rendered["estimated_tokens"] = cost
            return rendered
    # Even executive exceeds budget; return executive (the floor) with a flag.
    rendered = _apply_mode(result, OutputMode.EXECUTIVE)
    rendered["output_mode"] = OutputMode.EXECUTIVE.value
    rendered["estimated_tokens"] = estimate_tokens(rendered)
    rendered["budget_exceeded"] = True
    return rendered
