"""Opponent-tendency analysis tool.

Surfaces exploitable adjustments given an opponent tendency profile, grounded
in opponent-tendency notational analysis (Marcelino, Mesquita & Afonso 2008 on
setter tactical action; Papadimitriou et al. 2004 on serve/offence continuation;
Mesquita, Marcelino & Afonso 2009 score-related effects; Hughes & Franks 2004
notation). Flag-gated (enable_opponent_analysis).
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..base import Tool, ToolContext


class OpponentTool(Tool):
    name = "opponent"
    description = (
        "Analyze opponent tendencies (attack patterns, setter tendencies) and "
        "suggest exploitable adjustments across offence, blocking, and defence."
    )
    category = "tactics.opponent"
    requires_flags = ["enable_opponent_analysis"]
    input_schema = {
        "type": "object",
        "required": ["opponent_tendencies"],
        "properties": {
            "opponent_tendencies": {
                "type": "object",
                "required": ["setter_tendency", "attack_distribution"],
                "properties": {
                    "setter_tendency": {
                        "type": "string",
                        "enum": ["predictable", "balanced", "deceptive"],
                    },
                    "attack_distribution": {
                        "type": "string",
                        "enum": ["outside_heavy", "middle_heavy", "back_heavy", "balanced"],
                    },
                    "serve_type": {
                        "type": "string",
                        "enum": ["float", "jump_topspin", "short", "hybrid"],
                    },
                    "block_readiness": {"type": "string", "enum": ["low", "medium", "high"]},
                    "tip_frequency": {"type": "string", "enum": ["low", "medium", "high"]},
                    "attack_tempo": {"type": "string", "enum": ["slow", "medium", "fast"]},
                },
            },
        },
    }
    output_schema = {
        "type": "object",
        "required": ["exploitable_adjustments", "methodology"],
        "properties": {
            "exploitable_adjustments": {"type": "array", "items": {"type": "object"}},
            "priority_adjustments": {"type": "array", "items": {"type": "object"}},
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
        },
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        t = payload["opponent_tendencies"]
        adjustments: List[Dict[str, Any]] = []

        setter = t["setter_tendency"]
        if setter == "predictable":
            adjustments.append(
                {
                    "area": "blocking",
                    "observation": "Opponent setter is predictable; distribution reads are reliable.",
                    "adjustment": "Use commit blocking on the high-frequency hitter; seal the angle early.",
                    "priority": "high",
                }
            )
        elif setter == "deceptive":
            adjustments.append(
                {
                    "area": "blocking",
                    "observation": "Opponent setter is deceptive; hard to read distribution.",
                    "adjustment": "Use read blocking; stay disciplined on setter dump and back-row attacks.",
                    "priority": "high",
                }
            )
        else:
            adjustments.append(
                {
                    "area": "blocking",
                    "observation": "Opponent setter is balanced.",
                    "adjustment": "Hybrid read-commit: middle reads, outside commits to the most-fed hitter.",
                    "priority": "medium",
                }
            )

        dist = t["attack_distribution"]
        dist_notes = {
            "outside_heavy": (
                "Opponent attacks predominantly outside; "
                "strengthen perimeter/line defence and the outside double block."
            ),
            "middle_heavy": (
                "Opponent attacks through the middle; "
                "prioritise middle quick defence and front the 1st-step middle."
            ),
            "back_heavy": (
                "Opponent uses back-row attacks; "
                "prepare back-row defence alignment and a deeper back-row blocker read."
            ),
            "balanced": (
                "Opponent attack distribution is balanced; "
                "vary defensive zones pre-contact to find mis-allocations."
            ),
        }
        adjustments.append(
            {
                "area": "defense",
                "observation": dist_notes[dist].split(";")[0] + ".",
                "adjustment": dist_notes[dist].split(";")[1].strip() + ".",
                "priority": "high" if dist in ("outside_heavy", "middle_heavy") else "medium",
            }
        )

        serve = t.get("serve_type", "hybrid")
        if serve in ("float", "hybrid"):
            adjustments.append(
                {
                    "area": "serve receive",
                    "observation": f"Opponent serves {serve}; predictable flight path.",
                    "adjustment": "Tighten the serve-receive formation; aggressive first-ball attack off float serves.",
                    "priority": "medium",
                }
            )
        if serve in ("jump_topspin", "short"):
            adjustments.append(
                {
                    "area": "serve receive",
                    "observation": f"Opponent serves aggressive {serve}; pressure on passing.",
                    "adjustment": "Use a coverage-heavy formation (W/U); absorb pace; secure the pass over transition.",
                    "priority": "high",
                }
            )

        block_readiness = t.get("block_readiness", "medium")
        if block_readiness == "low":
            adjustments.append(
                {
                    "area": "offense",
                    "observation": "Opponent block readiness is low; slow/lazy block transitions.",
                    "adjustment": "Attack tempo up; use quick middle and combinations to beat the block; target seams.",
                    "priority": "high",
                }
            )
        elif block_readiness == "high":
            adjustments.append(
                {
                    "area": "offense",
                    "observation": "Opponent block is well-organised; strong double block.",
                    "adjustment": "Vary attack tempo and zones; use tool/shots off the block; exploit setter dump.",
                    "priority": "medium",
                }
            )

        tip = t.get("tip_frequency", "medium")
        if tip == "high":
            adjustments.append(
                {
                    "area": "defense",
                    "observation": "Opponent tips/dumps frequently behind the block.",
                    "adjustment": "Deploy a man-up deep defender for tips; front the setter dump.",
                    "priority": "high",
                }
            )

        tempo = t.get("attack_tempo", "medium")
        if tempo == "fast":
            adjustments.append(
                {
                    "area": "blocking/defense",
                    "observation": "Opponent attack tempo is fast; short read window.",
                    "adjustment": "Front the middle quick early; commit when the setter's hands telegraph the quick.",
                    "priority": "medium",
                }
            )

        priority = [a for a in adjustments if a["priority"] == "high"]
        if not priority:
            priority = [a for a in adjustments if a["priority"] == "medium"]

        rationale = (
            "Adjustments derived by mapping opponent-tendency observations to "
            "exploitable channels and counter-actions, ranked by priority. "
            "Validate against current match footage before final selection."
        )

        return {
            "exploitable_adjustments": adjustments,
            "priority_adjustments": priority,
            "rationale": rationale,
            "methodology": "Opponent-tendency analysis (notational analysis applied)",
            "citations": [
                KC["marcelino_mesquita_afonso_2008"],
                KC["papadimitriou_2004"],
                KC["mesquita_marcelino_afonso_2009"],
                KC["hughes_franks_2004"],
                KC["afonso_mesquita_marcelino_silva_2010"],
            ],
            "guardrails": [
                "Tendencies are match- and personnel-specific; re-scout when opposition changes personnel.",
                "Avoid over-fitting to a single match sample; prefer a 2-3 match trend.",
                "Confirm referee tendencies (e.g., net/centre-line interpretation) before committing.",
                "Treat as a planning aid; combine with live in-match adjustment.",
            ],
        }
