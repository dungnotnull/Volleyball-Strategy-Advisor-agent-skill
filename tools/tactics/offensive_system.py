"""Offensive-system design tool (5-1, 6-2, 4-2) for a given roster profile.

Grounded in offensive-system theory (Selinger 1986; Kenny & Gregory 2016;
Afonso et al. 2010 attack-tempo determinants; Castro, Souza & Mesquita 2011;
Sheppard, Gabbett & Stanganelli 2009; USA Volleyball CAP 2020). Recommends an
offensive system and a rotation/lineup configuration via weighted MCDA.
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..schemas import DECISION_SCORING_SCHEMA, GROUNDING_SCHEMA
from ..base import Tool, ToolContext
from .scoring import rank_options, threshold_label, level_value


class OffensiveSystemTool(Tool):
    name = "offensive_system"
    description = (
        "Design and evaluate offensive systems (5-1, 6-2, 4-2) for a given "
        "roster profile; recommends the system, rotation/lineup configuration, "
        "and attack-tempo alignment."
    )
    category = "tactics.offense"
    input_schema = {
        "type": "object",
        "required": ["roster_profile"],
        "properties": {
            "roster_profile": {
                "type": "object",
                "required": ["setters_available", "setter_quality", "hitter_depth"],
                "properties": {
                    "setters_available": {"type": "integer", "minimum": 1, "maximum": 3},
                    "setter_quality": {"type": "string", "enum": ["low", "medium", "high"]},
                    "hitter_depth": {"type": "string", "enum": ["low", "medium", "high"]},
                    "attack_tempo": {"type": "string", "enum": ["slow", "medium", "fast"]},
                    "team_level": {"type": "string", "enum": ["youth", "competitive", "elite"]},
                },
            },
            "preferred_system": {"type": "string", "enum": ["5-1", "6-2", "4-2", "any"]},
        },
    }
    output_schema = {
        "type": "object",
        "required": ["recommended_system", "system_config", "scoring", "methodology"],
        "properties": {
            "recommended_system": {"type": "string"},
            "system_config": {"type": "object"},
            "scoring": DECISION_SCORING_SCHEMA,
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
            "grounding": GROUNDING_SCHEMA,
        },
    }

    # MCDA criteria per system (intrinsic profiles).
    _SYSTEMS = {
        "5-1": {
            "setter_consistency": 0.95,  # one setter runs all rotations
            "offensive_diversity": 0.55,  # 5 hitters, predictable personnel
            "hitter_load_balance": 0.45,  # high load on front-row hitters
            "tempo_capability": 0.85,  # strong chemistry -> fast tempo
            "substitution_flexibility": 0.35,
            "setter_demand": 0.9,  # needs an elite, durable setter
        },
        "6-2": {
            "setter_consistency": 0.6,  # two setters alternate
            "offensive_diversity": 0.9,  # 6 attackers, varied options
            "hitter_load_balance": 0.85,
            "tempo_capability": 0.7,
            "substitution_flexibility": 0.95,  # setters sub back-row -> flexibility
            "setter_demand": 0.55,
        },
        "4-2": {
            "setter_consistency": 0.5,  # front-row setters only
            "offensive_diversity": 0.35,  # only 4 attackers
            "hitter_load_balance": 0.4,
            "tempo_capability": 0.4,  # slower, front-row sets
            "substitution_flexibility": 0.6,
            "setter_demand": 0.3,  # lower technical demand
        },
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        profile = payload["roster_profile"]
        setters_available = profile["setters_available"]
        setter_q = level_value(profile["setter_quality"])
        hitter_depth = level_value(profile["hitter_depth"])
        tempo = profile.get("attack_tempo", "medium")
        preferred = payload.get("preferred_system", "any")

        # Feasibility gate: 6-2 and 4-2 need >=2 setters.
        feasible: List[str] = []
        for sys_name in ("5-1", "6-2", "4-2"):
            if sys_name in ("6-2", "4-2") and setters_available < 2:
                continue
            feasible.append(sys_name)
        if not feasible:  # defensive: always allow 5-1
            feasible = ["5-1"]

        # Weights shift with roster capability & tempo preference.
        tempo_weight = {"slow": 0.15, "medium": 0.22, "fast": 0.32}[tempo]
        weights = {
            "setter_consistency": 0.25 + 0.15 * setter_q,
            "offensive_diversity": 0.15 + 0.2 * hitter_depth,
            "hitter_load_balance": 0.15,
            "tempo_capability": tempo_weight,
            "substitution_flexibility": 0.1 + 0.1 * hitter_depth,
            "setter_demand_avoid": 0.15 * (1 - setter_q),
        }

        options: List[Dict[str, float]] = []
        for sys_name in feasible:
            base = dict(self._SYSTEMS[sys_name])
            base["setter_demand_avoid"] = 1 - base["setter_demand"]
            # Capability match: punish systems the roster cannot staff well.
            if sys_name == "5-1" and setter_q < 0.6:
                base["setter_consistency"] *= 0.75
            if sys_name in ("6-2", "4-2") and setters_available < 2:
                base["setter_consistency"] *= 0.5
            options.append(base)

        ranked = rank_options(options, weights)
        best_idx, best_score = ranked[0]
        best_name = feasible[best_idx]
        band = threshold_label(best_score, (0.75, 0.55, 0.35))

        # Honour explicit preference if feasible (still scored for audit).
        if preferred in feasible and preferred != "any":
            best_name = preferred
            best_idx = feasible.index(preferred)
            best_score = ranked[[feasible[i] for i, _ in ranked].index(preferred)][1]
            band = threshold_label(best_score, (0.75, 0.55, 0.35))

        system_config = self._build_config(best_name, profile)
        ranked_pairs = []
        for idx, score in ranked:
            ranked_pairs.append({"label": feasible[idx], "score": round(score, 3)})

        rationale = (
            f"Using a weighted MCDA scoring model over setter-consistency, "
            f"offensive-diversity, hitter-load-balance, tempo-capability, "
            f"substitution-flexibility, and setter-demand criteria (weights "
            f"{weights}), the '{best_name}' system scored {best_score:.2f} "
            f"({band}) for a roster with {setters_available} setter(s), "
            f"{profile['setter_quality']}-quality setting, "
            f"{profile['hitter_depth']} hitter depth, and {tempo} tempo."
        )

        return {
            "recommended_system": best_name,
            "system_config": system_config,
            "scoring": {
                "method": "weighted MCDA",
                "weights": weights,
                "feasible_systems": feasible,
                "options": ranked_pairs,
                "best_band": band,
            },
            "rationale": rationale,
            "methodology": "Offensive-system theory (5-1 vs 6-2 vs 4-2 rotation systems)",
            "citations": [
                KC["selinger_1986"],
                KC["kenny_gregory_2016"],
                KC["afonso_mesquita_marcelino_silva_2010"],
                KC["castro_souza_mesquita_2011"],
                KC["sheppard_gabbett_stanganelli_2009"],
                KC["usav_cap_2020"],
            ],
            "guardrails": [
                "System selection is roster-dependent; never field a 6-2/4-2 with only one setter.",
                "A 5-1 demands an elite, durable setter; reconsider if setter quality is low.",
                "4-2 suits youth/development teams; elite teams favour 5-1 or 6-2 for tempo.",
                "Treat as a planning aid; validate against roster and opponent scouting.",
            ],
        }

    def _build_config(self, sys_name: str, profile: Dict[str, Any]) -> Dict[str, Any]:
        tempo = profile.get("attack_tempo", "medium")
        if sys_name == "5-1":
            return {
                "system": "5-1",
                "setters": 1,
                "hitters": 5,
                "rotation_notes": (
                    "One setter in all six rotations; three front-row attackers "
                    "available each rotation. Build setter-hitter chemistry for "
                    "fast tempo (1st and 2nd-step attacks)."
                ),
                "attack_tempo_alignment": self._tempo_notes(tempo),
                "substitution_policy": "Conservative; use defensive specialist (DS) for one back-row hitter.",
                "level_fit": "Elite / advanced competitive",
            }
        if sys_name == "6-2":
            return {
                "system": "6-2",
                "setters": 2,
                "hitters": 6,
                "rotation_notes": (
                    "Back-row setter sets; the three front-row attackers are always "
                    "hitters. Two setters share the load; substitution when a setter "
                    "rotates to the back row to set."
                ),
                "attack_tempo_alignment": self._tempo_notes(tempo),
                "substitution_policy": "Libero/substitution enters for back-row setter to maximise attacking options.",
                "level_fit": "Competitive / elite with two capable setters",
            }
        return {
            "system": "4-2",
            "setters": 2,
            "hitters": 4,
            "rotation_notes": (
                "Front-row setter sets when in the front row; only two front-row "
                "attackers plus the setter. Simpler transitions; lower tempo."
            ),
            "attack_tempo_alignment": self._tempo_notes(tempo)
            + " (front-row sets limit top tempo)",
            "substitution_policy": "Moderate; limited attacking options.",
            "level_fit": "Youth / development / recreational",
        }

    @staticmethod
    def _tempo_notes(tempo: str) -> str:
        if tempo == "fast":
            return "Prioritise 1st-step (quick middle) and 2nd-step attacks to challenge the block."
        if tempo == "medium":
            return "Mix 1st-step middle with 2nd/3rd-step pin attacks to vary block timing."
        return "Favour high-outside 3rd-step sets; reduce risk on out-of-system plays."
