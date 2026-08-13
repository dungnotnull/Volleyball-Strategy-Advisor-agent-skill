"""Shared, reusable JSON-schema fragments for tool output contracts.

These fragments let the decision tools declare a *nested* contract for their
MCDA ``scoring`` block (and the optional ``grounding`` block) so that strict
output validation enforces the structure - not just the top-level keys.

``DECISION_SCORING_SCHEMA`` is used by the four MCDA-decision tools
(offensive_system, serve_receive, blocking, defense) whose scoring block carries
ranked per-option scores and a qualitative band. analytics/training/opponent use
tool-specific scoring shapes and keep a loose ``{"type": "object"}`` contract.
"""

from __future__ import annotations

from typing import Any, Dict

# A single ranked option in an MCDA table: {label, score}.
OPTION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["label", "score"],
    "properties": {
        "label": {"type": "string", "minLength": 1},
        "score": {"type": "number", "minimum": 0, "maximum": 1},
    },
}

# The shared MCDA scoring block for decision tools.
DECISION_SCORING_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["method", "weights", "options", "best_band"],
    "properties": {
        "method": {"type": "string", "minLength": 1},
        "weights": {"type": "object", "minProperties": 1},
        "options": {"type": "array", "minItems": 1, "items": OPTION_SCHEMA},
        "best_band": {"type": "string", "enum": ["high", "medium", "low", "very-low"]},
    },
}

# Optional grounding block (added by the runner after tool execution, so it is
# never a *required* field of a tool's own output - validated where present).
GROUNDING_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["primary_reference", "methodology", "retrieved_principles", "applied_checklist"],
    "properties": {
        "primary_reference": {"type": "string", "minLength": 1},
        "methodology": {"type": "string", "minLength": 1},
        "retrieved_principles": {"type": "array"},
        "applied_checklist": {"type": "array"},
        "supporting_references": {"type": "array"},
        "source_citations": {"type": "array"},
        "grounding_note": {"type": "string"},
    },
}
