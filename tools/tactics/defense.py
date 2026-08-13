"""Back-row defensive-formation tool.

Designs back-court defensive schemes (perimeter, rotation, man-up/deep, base)
given squad dig/coverage capability and the opponent attack profile, grounded
in defensive coverage theory (Beal 1989; USAV CAP 2020; Kenny & Gregory 2016;
Mesquita, Marcelino & Afonso 2009 score-related effects).
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..schemas import DECISION_SCORING_SCHEMA, GROUNDING_SCHEMA
from ..base import Tool, ToolContext
from .scoring import weighted_mcda, threshold_label, level_value


class DefenseTool(Tool):
    name = "defense"
    description = (
        "Design back-row defensive formations (perimeter, rotation, man-up/deep, "
        "base) and evaluate trade-offs against squad capability and the opponent "
        "attack profile."
    )
    category = "tactics.defense"
    input_schema = {
        "type": "object",
        "required": ["squad_profile", "opponent_profile"],
        "properties": {
            "squad_profile": {
                "type": "object",
                "required": ["dig_skill", "court_coverage"],
                "properties": {
                    "dig_skill": {"type": "string", "enum": ["low", "medium", "high"]},
                    "court_coverage": {"type": "string", "enum": ["low", "medium", "high"]},
                    "libero_quality": {"type": "string", "enum": ["low", "medium", "high"]},
                    "communication": {"type": "string", "enum": ["low", "medium", "high"]},
                },
            },
            "opponent_profile": {
                "type": "object",
                "required": ["attack_zones", "tip_frequency"],
                "properties": {
                    "attack_zones": {
                        "type": "string",
                        "enum": ["outside_heavy", "middle_heavy", "back_heavy", "balanced"],
                    },
                    "tip_frequency": {"type": "string", "enum": ["low", "medium", "high"]},
                    "attack_tempo": {"type": "string", "enum": ["slow", "medium", "fast"]},
                },
            },
        },
    }
    output_schema = {
        "type": "object",
        "required": ["recommended_formation", "formation_config", "scoring", "methodology"],
        "properties": {
            "recommended_formation": {"type": "string"},
            "formation_config": {"type": "object"},
            "scoring": DECISION_SCORING_SCHEMA,
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
            "grounding": GROUNDING_SCHEMA,
        },
    }

    _FORMATIONS = {
        "perimeter": {
            "line_coverage": 0.85,
            "seam_coverage": 0.7,
            "tip_coverage": 0.45,
            "transition_to_offense": 0.65,
            "coverage_demand": 0.7,
            "description": "Defenders on the perimeter protect lines/seams; strong vs power hitting.",
        },
        "rotation": {
            "line_coverage": 0.6,
            "seam_coverage": 0.85,
            "tip_coverage": 0.6,
            "transition_to_offense": 0.7,
            "coverage_demand": 0.8,
            "description": "Defenders rotate toward the attacker's zone; strong vs predictable attack zones.",
        },
        "man_up_deep": {
            "line_coverage": 0.7,
            "seam_coverage": 0.6,
            "tip_coverage": 0.9,
            "transition_to_offense": 0.5,
            "coverage_demand": 0.65,
            "description": "Deep defenders plus an up-defender for tips/dumps; strong vs high tip frequency.",
        },
        "base_rotation": {
            "line_coverage": 0.7,
            "seam_coverage": 0.7,
            "tip_coverage": 0.6,
            "transition_to_offense": 0.6,
            "coverage_demand": 0.6,
            "description": "Standard base rotation defense; balanced, lower specialisation demand.",
        },
    }

    _ZONE_MATCH = {
        "outside_heavy": {
            "perimeter": 0.9,
            "rotation": 0.7,
            "man_up_deep": 0.55,
            "base_rotation": 0.6,
        },
        "middle_heavy": {
            "perimeter": 0.6,
            "rotation": 0.9,
            "man_up_deep": 0.6,
            "base_rotation": 0.65,
        },
        "back_heavy": {
            "perimeter": 0.7,
            "rotation": 0.6,
            "man_up_deep": 0.85,
            "base_rotation": 0.6,
        },
        "balanced": {"perimeter": 0.8, "rotation": 0.8, "man_up_deep": 0.65, "base_rotation": 0.75},
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        squad = payload["squad_profile"]
        opp = payload["opponent_profile"]
        dig = level_value(squad["dig_skill"])
        coverage = level_value(squad["court_coverage"])
        libero = level_value(squad.get("libero_quality", "medium"))
        comm = level_value(squad.get("communication", "medium"))
        zones = opp["attack_zones"]
        tip = opp["tip_frequency"]
        tempo = opp.get("attack_tempo", "medium")

        candidates: List[Dict[str, Any]] = []
        for name, base in self._FORMATIONS.items():
            entry = {k: v for k, v in base.items() if isinstance(v, float)}
            entry["label"] = name
            entry["zone_match"] = self._ZONE_MATCH[zones][name]
            # Tip frequency match: high tip favours man_up_deep.
            tip_match = {
                "low": {
                    "perimeter": 0.7,
                    "rotation": 0.7,
                    "man_up_deep": 0.5,
                    "base_rotation": 0.7,
                },
                "medium": {
                    "perimeter": 0.6,
                    "rotation": 0.65,
                    "man_up_deep": 0.75,
                    "base_rotation": 0.65,
                },
                "high": {
                    "perimeter": 0.4,
                    "rotation": 0.55,
                    "man_up_deep": 0.95,
                    "base_rotation": 0.55,
                },
            }[tip]
            entry["tip_match"] = tip_match[name]
            entry["capability_match"] = weighted_mcda(
                {
                    "dig": 1 - abs(dig - base["coverage_demand"]),
                    "coverage": min(1.0, coverage / base["coverage_demand"])
                    if base["coverage_demand"]
                    else 0,
                    "libero": libero,
                    "comm": comm,
                },
                {"dig": 0.35, "coverage": 0.25, "libero": 0.2, "comm": 0.2},
            )
            candidates.append(entry)

        weights = {
            "line_coverage": 0.2,
            "seam_coverage": 0.15,
            "tip_coverage": 0.15,
            "transition_to_offense": 0.1,
            "zone_match": 0.15,
            "tip_match": 0.1,
            "capability_match": 0.15,
        }
        for c in candidates:
            c["score"] = weighted_mcda({k: c[k] for k in weights}, weights)
        candidates.sort(key=lambda x: x["score"], reverse=True)
        best = candidates[0]
        band = threshold_label(best["score"], (0.7, 0.55, 0.35))

        rationale = (
            f"Using a weighted MCDA scoring model over line-coverage, "
            f"seam-coverage, tip-coverage, transition-to-offense, zone-match, "
            f"tip-match, and capability-match criteria (weights {weights}), the "
            f"'{best['label']}' formation scored {best['score']:.2f} ({band}) "
            f"against a {zones} attack with {tip} tip frequency."
        )

        return {
            "recommended_formation": best["label"],
            "formation_config": {
                "formation": best["label"],
                "description": self._FORMATIONS[best["label"]]["description"],
                "libero_position": self._libero_position(best["label"]),
                "up_defender": best["label"] == "man_up_deep",
                "block_defense_alignment": (
                    "Coordinate back-row seams with the block: block the angle, "
                    "defend the line; or block the line, defend the angle."
                ),
                "tempo_note": (
                    f"Opponent {tempo} tempo - adjust release timing; faster "
                    f"tempo shortens the read window."
                ),
            },
            "scoring": {
                "method": "weighted MCDA",
                "weights": weights,
                "options": [
                    {"label": c["label"], "score": round(c["score"], 3)} for c in candidates
                ],
                "best_band": band,
            },
            "rationale": rationale,
            "methodology": "Back-row defensive-formation theory (perimeter / rotation / man-up)",
            "citations": [
                KC["beal_1989"],
                KC["usav_cap_2020"],
                KC["kenny_gregory_2016"],
                KC["mesquita_marcelino_afonso_2009"],
                KC["palao_santos_urena_2004"],
            ],
            "guardrails": [
                "Block-defence alignment must be rehearsed; never leave the defended seam unprotected.",
                "Man-up deep sacrifices line coverage for tips; use only when tip frequency is genuinely high.",
                "Communication gates rotation defense; weak communication breaks seams.",
                "Treat as a planning aid; confirm against opponent attack-zone scouting.",
            ],
        }

    @staticmethod
    def _libero_position(formation: str) -> str:
        return {
            "perimeter": "Deep middle-back to defend the line and seam behind the block.",
            "rotation": "Libero rotates to the attacker's zone; primary digger.",
            "man_up_deep": "Libero deep middle-back; the up-defender fronts tips/dumps.",
            "base_rotation": "Libero in the deep middle-back base position.",
        }[formation]
