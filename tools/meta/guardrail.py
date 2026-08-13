"""Guardrail tool - enforces domain safety / scope guardrails.

Wraps every skill response with the explicit guardrails declared in
PROJECT-detail.md 4, ensuring consistent disclaimers and scope limits are
appended to outputs regardless of which tactical tool produced them.
"""

from __future__ import annotations

from typing import Any, Dict

from ..base import Tool, ToolContext


class GuardrailTool(Tool):
    name = "guardrail"
    description = (
        "Enforce domain safety / scope guardrails: appends disclaimers, flags "
        "uncertainty, and ensures professional consultation guidance."
    )
    category = "meta"
    input_schema = {
        "type": "object",
        "required": ["tool_output"],
        "properties": {
            "tool_output": {"type": "object"},
            "add_disclaimer": {"type": "boolean"},
            "context_summary": {"type": "string"},
        },
    }
    output_schema = {
        "type": "object",
        "required": ["guarded_output", "guardrails"],
        "properties": {
            "guarded_output": {"type": "object"},
            "guardrails": {"type": "array", "items": {"type": "string"}},
            "disclaimer": {"type": "string"},
        },
    }

    DOMAIN_GUARDRAILS = [
        "Remain factual and grounded in named methodologies; avoid unsupported certainty.",
        "Where evidence is mixed or contested, state this explicitly rather than presenting one view as settled.",
        "Tactical recommendations are planning aids - confirm with match footage, scouting data, and player capability.",
        "Encourage professional consultation (qualified coaches, sports scientists, medical staff) where the topic genuinely warrants it.",
        "Respect safety considerations for jumping/landing, blocking penetration, and net/centre-line rules.",
        "Do not fabricate citations beyond SECOND-BRAIN-KNOWLEDGE-PAPER.md; flag unsourced claims.",
    ]

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        if not ctx.settings.flags.enforce_guardrails:
            return {
                "guarded_output": payload["tool_output"],
                "guardrails": [],
                "disclaimer": "",
            }
        disclaimer = (
            "This advisory output is grounded in established volleyball coaching "
            "science and match-analytics research, but remains a planning aid. Confirm "
            "recommendations against current match footage, scouting data, squad "
            "capability, and referee interpretations, and consult qualified coaching, "
            "sports-science, and medical professionals where decisions carry injury, "
            "safety, or welfare implications."
        )
        guarded = dict(payload["tool_output"])
        guardrails = list(self.DOMAIN_GUARDRAILS)
        existing = guarded.get("guardrails")
        if isinstance(existing, list):
            guardrails = existing + guardrails
        guarded["guardrails"] = guardrails
        if not getattr(ctx.settings.flags, "include_citations", True):
            guarded.pop("citations", None)
        if payload.get("add_disclaimer", True):
            guarded["disclaimer"] = disclaimer
        return {
            "guarded_output": guarded,
            "guardrails": guardrails,
            "disclaimer": disclaimer,
        }
