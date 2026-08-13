"""Training-session design tool - periodization-aligned session templates.

Grounded in periodization theory (Bondarchuk 2007; Matveyev 1981) with
volleyball-specific physiological demands (Lidor & Ziv 2010; Sheppard, Gabbett
& Stanganelli 2009) and skill acquisition (Laios & Kioumourtzoglou 2010 motor
learning). Produces a microcycle session plan aligned to a tactical objective.
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..base import Tool, ToolContext
from .scoring import weighted_mcda, level_value


class TrainingTool(Tool):
    name = "training"
    description = (
        "Design periodization-aligned training-session plans aligned to a "
        "tactical objective, with session load and recovery considerations."
    )
    category = "tactics.training"
    requires_flags = ["enable_training_design"]
    input_schema = {
        "type": "object",
        "required": ["tactical_objective", "week_in_cycle", "days_per_week"],
        "properties": {
            "tactical_objective": {
                "type": "string",
                "enum": [
                    "offensive_system_execution",
                    "serve_receive_passing",
                    "blocking_scheme",
                    "defense_coverage",
                    "transition_offense",
                    "serving_accuracy",
                    "skill_acquisition",
                ],
            },
            "week_in_cycle": {"type": "integer", "minimum": 1, "maximum": 16},
            "days_per_week": {"type": "integer", "minimum": 1, "maximum": 6},
            "match_day_offset": {"type": "integer", "minimum": 1, "maximum": 14},
            "squad_load_capacity": {"type": "string", "enum": ["low", "medium", "high"]},
        },
    }
    output_schema = {
        "type": "object",
        "required": ["microcycle", "methodology"],
        "properties": {
            "microcycle": {"type": "array", "items": {"type": "object"}},
            "periodization_phase": {"type": "string"},
            "load_profile": {"type": "object"},
            "scoring": {"type": "object"},
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
        },
    }

    # Base session templates per tactical objective.
    _TEMPLATES = {
        "offensive_system_execution": {
            "focus": "rotation/lineup reps + setter-hitter tempo + first-ball attack",
            "intensity": 0.7,
            "contact": 0.4,
            "skill": 0.85,
        },
        "serve_receive_passing": {
            "focus": "serve-receive formations + platform technique + reception quality",
            "intensity": 0.55,
            "contact": 0.2,
            "skill": 0.9,
        },
        "blocking_scheme": {
            "focus": "read/commit blocking reps + footwork + penetration timing",
            "intensity": 0.65,
            "contact": 0.3,
            "skill": 0.85,
        },
        "defense_coverage": {
            "focus": "back-row formations + digging + block-defence alignment",
            "intensity": 0.8,
            "contact": 0.5,
            "skill": 0.7,
        },
        "transition_offense": {
            "focus": "dig-to-attack transition + repeated high-intensity rallies",
            "intensity": 0.9,
            "contact": 0.45,
            "skill": 0.65,
        },
        "serving_accuracy": {
            "focus": "serve accuracy + location + serve-and-defend sequences",
            "intensity": 0.5,
            "contact": 0.15,
            "skill": 0.9,
        },
        "skill_acquisition": {
            "focus": "individual & positional skill refinement (motor learning)",
            "intensity": 0.45,
            "contact": 0.2,
            "skill": 1.0,
        },
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        objective = payload["tactical_objective"]
        week = payload["week_in_cycle"]
        days = min(max(payload["days_per_week"], 1), 6)
        md_offset = payload.get("match_day_offset", 7)
        capacity = level_value(payload.get("squad_load_capacity", "medium"))

        tmpl = self._TEMPLATES[objective]
        phase = self._periodization_phase(week)
        scale = {"accumulation": 0.8, "intensification": 1.0, "realization": 0.6, "recovery": 0.4}[
            phase
        ]
        intensity = tmpl["intensity"] * scale * (0.6 + 0.4 * capacity)
        intensity = min(0.98, max(0.2, intensity))

        microcycle: List[Dict[str, Any]] = []
        for d in range(1, days + 1):
            days_to_match = md_offset - d
            day_intensity = intensity
            day_type = "tactical"
            if days_to_match <= 0:
                day_type = "match"
                day_intensity = 0.4
            elif days_to_match == 1:
                day_type = "activation"
                day_intensity = 0.4
            elif days_to_match == 2:
                day_type = "taper"
                day_intensity = 0.6
            microcycle.append(
                {
                    "day": d,
                    "days_to_match": days_to_match,
                    "type": day_type,
                    "focus": tmpl["focus"],
                    "target_rpe": round(day_intensity, 2),
                    "session_load_units": round(day_intensity * 60, 1),
                    "contact_load": round(tmpl["contact"] * day_intensity, 2),
                    "skill_emphasis": round(tmpl["skill"], 2),
                }
            )

        load_profile = {
            "weekly_intensity_avg": round(
                sum(s["target_rpe"] for s in microcycle) / len(microcycle), 2
            ),
            "weekly_contact_load": round(sum(s["contact_load"] for s in microcycle), 2),
            "objective_match_score": round(
                weighted_mcda(
                    {
                        "skill": tmpl["skill"],
                        "intensity": tmpl["intensity"],
                        "contact": tmpl["contact"],
                    },
                    {"skill": 0.4, "intensity": 0.35, "contact": 0.25},
                ),
                3,
            ),
        }

        rationale = (
            f"Periodization phase '{phase}' (week {week}) scales the base "
            f"'{objective}' template intensity by {scale:.1f} and squad capacity "
            f"{capacity:.1f}, tapering across the {days}-day microcycle toward match day."
        )

        return {
            "microcycle": microcycle,
            "periodization_phase": phase,
            "load_profile": load_profile,
            "scoring": {
                "method": "periodized load scaling",
                "base_template": objective,
                "phase": phase,
                "capacity": capacity,
                "scale": scale,
            },
            "rationale": rationale,
            "methodology": "Periodization theory (Bondarchuk/Matveyev) applied to volleyball training design",
            "citations": [
                KC["bondarchuk_2007"],
                KC["matveyev_1981"],
                KC["lidor_ziv_2010"],
                KC["sheppard_gabbett_stanganelli_2009"],
                KC["laios_kioumourtzoglou_2010"],
            ],
            "guardrails": [
                "Monitor acute:chronic workload ratio; avoid spikes above ~1.5.",
                "Reduce jump/contact load if soreness or injury rate rises week-over-week.",
                "Skill acquisition needs quality reps; preserve quality over quantity (Bondarchuk specificity).",
                "Volleyball is a high-repetition jump sport; manage jump volume to protect knees/ankles.",
            ],
        }

    @staticmethod
    def _periodization_phase(week: int) -> str:
        cycle = ((week - 1) % 4) + 1
        return {1: "accumulation", 2: "intensification", 3: "realization", 4: "recovery"}[cycle]
