"""Serve-receive formation & passing-strategy tool.

Designs serve-receive formations (W, U, 3-person, 2-person/overlap) and a
passing strategy given passer quality and the opponent's serve type, grounded
in serve-receive formation and passing-efficiency analytics
(Papadimitriou et al. 2004; Laios & Kioumourtzoglou 2010; USAV CAP 2020).
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..schemas import DECISION_SCORING_SCHEMA, GROUNDING_SCHEMA
from ..base import Tool, ToolContext
from .scoring import weighted_mcda, threshold_label, level_value


class ServeReceiveTool(Tool):
    name = "serve_receive"
    description = (
        "Design serve-receive formations and passing-strategy recommendations "
        "for a given passer quality and opponent serve type."
    )
    category = "tactics.offense"
    input_schema = {
        "type": "object",
        "required": ["passer_quality", "opponent_serve"],
        "properties": {
            "passer_quality": {"type": "string", "enum": ["low", "medium", "high"]},
            "opponent_serve": {
                "type": "string",
                "enum": ["float", "jump_topspin", "short", "hybrid"],
            },
            "formation": {
                "type": "string",
                "enum": ["W", "U", "three_person", "two_person", "any"],
            },
            "libero_receiving": {"type": "boolean"},
        },
    }
    output_schema = {
        "type": "object",
        "required": ["recommended_formation", "formation_config", "scoring", "methodology"],
        "properties": {
            "recommended_formation": {"type": "string"},
            "formation_config": {"type": "object"},
            "passing_strategy": {"type": "object"},
            "scoring": DECISION_SCORING_SCHEMA,
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
            "grounding": GROUNDING_SCHEMA,
        },
    }

    # MCDA criteria per formation (intrinsic profiles).
    _FORMATIONS = {
        "W": {
            "coverage": 1.0,
            "transition_speed": 0.4,
            "passing_accuracy": 0.55,
            "seam_risk": 0.35,  # lower is better -> inverted below
            "passer_skill_demand": 0.35,
        },
        "U": {
            "coverage": 0.8,
            "transition_speed": 0.65,
            "passing_accuracy": 0.75,
            "seam_risk": 0.45,
            "passer_skill_demand": 0.55,
        },
        "three_person": {
            "coverage": 0.6,
            "transition_speed": 0.9,
            "passing_accuracy": 0.8,
            "seam_risk": 0.6,
            "passer_skill_demand": 0.8,
        },
        "two_person": {
            "coverage": 0.4,
            "transition_speed": 1.0,
            "passing_accuracy": 0.7,
            "seam_risk": 0.8,
            "passer_skill_demand": 0.95,
        },
    }

    # Opponent serve -> formation match bonus.
    _SERVE_MATCH = {
        "float": {"W": 0.7, "U": 0.85, "three_person": 0.9, "two_person": 1.0},
        "jump_topspin": {"W": 1.0, "U": 0.85, "three_person": 0.6, "two_person": 0.4},
        "short": {"W": 0.8, "U": 0.9, "three_person": 0.85, "two_person": 0.5},
        "hybrid": {"W": 0.85, "U": 0.9, "three_person": 0.75, "two_person": 0.55},
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        passer = level_value(payload["passer_quality"])
        serve = payload["opponent_serve"]
        formation_pref = payload.get("formation", "any")
        libero_rx = payload.get("libero_receiving", True)

        candidates: List[Dict[str, Any]] = []
        for name, base in self._FORMATIONS.items():
            entry = dict(base)
            entry["seam_risk_avoid"] = 1 - base["seam_risk"]
            entry["serve_match"] = self._SERVE_MATCH[serve][name]
            # Capability match: high passer quality raises high-skill formations.
            entry["capability_match"] = 1 - abs(passer - base["passer_skill_demand"])
            # Libero receiving boosts accuracy/coverage for multi-person forms.
            if libero_rx and name in ("W", "U", "three_person"):
                entry["passing_accuracy"] = min(1.0, entry["passing_accuracy"] + 0.08)
            entry["label"] = name
            candidates.append(entry)

        weights = {
            "coverage": 0.2,
            "transition_speed": 0.2,
            "passing_accuracy": 0.25,
            "seam_risk_avoid": 0.1,
            "serve_match": 0.15,
            "capability_match": 0.1,
        }
        for c in candidates:
            c["score"] = weighted_mcda({k: c[k] for k in weights}, weights)
        candidates.sort(key=lambda x: x["score"], reverse=True)
        best = candidates[0]
        band = threshold_label(best["score"], (0.7, 0.55, 0.35))

        if formation_pref != "any" and formation_pref in self._FORMATIONS:
            for c in candidates:
                if c["label"] == formation_pref:
                    best = c
                    band = threshold_label(c["score"], (0.7, 0.55, 0.35))
                    break

        formation_config = self._build_config(best["label"], libero_rx)
        passing_strategy = self._passing_strategy(serve, payload["passer_quality"], best["label"])

        rationale = (
            f"Using a weighted MCDA scoring model over coverage, transition-speed, "
            f"passing-accuracy, seam-risk, serve-match, and capability-match criteria "
            f"(weights {weights}), the '{best['label']}' formation scored "
            f"{best['score']:.2f} ({band}) against a {serve} serve with "
            f"{payload['passer_quality']} passer quality."
        )

        return {
            "recommended_formation": best["label"],
            "formation_config": formation_config,
            "passing_strategy": passing_strategy,
            "scoring": {
                "method": "weighted MCDA",
                "weights": weights,
                "options": [
                    {"label": c["label"], "score": round(c["score"], 3)} for c in candidates
                ],
                "best_band": band,
            },
            "rationale": rationale,
            "methodology": "Serve-receive formation and passing-efficiency analytics",
            "citations": [
                KC["papadimitriou_2004"],
                KC["laios_kioumourtzoglou_2010"],
                KC["usav_cap_2020"],
                KC["selinger_1986"],
                KC["kenny_gregory_2016"],
            ],
            "guardrails": [
                "Passer quality gates aggressive small-formations; do not field a 2-person receive with weak passers.",
                "Reception quality drives offence continuation - prioritise passing over transition unless passing is elite.",
                "Hybrid serves require adaptable formations; rehearse transitions between formations in practice.",
                "Treat as a planning aid; validate against opponent serve scouting.",
            ],
        }

    @staticmethod
    def _build_config(name: str, libero_rx: bool) -> Dict[str, Any]:
        desc = {
            "W": "Five-person W: five passers spread in a W shape; maximum coverage, weakest attack transition.",
            "U": "Four-person U: four passers in a shallow U; balanced coverage and transition.",
            "three_person": "Three-person: libero + two passers; aggressive transition, demands elite passing.",
            "two_person": "Two-person overlap: two primary passers; maximal transition, elite passers only.",
        }
        passers = {"W": 5, "U": 4, "three_person": 3, "two_person": 2}[name]
        return {
            "formation": name,
            "passers": passers,
            "libero_receiving": libero_rx if name != "two_person" else False,
            "description": desc[name],
            "transition_priority": {
                "W": "secure_pass",
                "U": "balanced",
                "three_person": "fast_transition",
                "two_person": "fast_transition",
            }[name],
        }

    @staticmethod
    def _passing_strategy(serve: str, passer_quality: str, formation: str) -> Dict[str, Any]:
        serve_notes = {
            "float": "Float serve: read the trajectory late; pass with platform angle to target, avoid overpass.",
            "jump_topspin": "Jump topspin: drop and absorb pace; control the ball up to the setter target zone.",
            "short": "Short serve: release forward quickly; communication to avoid seam collisions.",
            "hybrid": "Hybrid serve: assign a serve-read caller; passers adjust depth pre-serve.",
        }
        transition = (
            "Prioritise a controlled pass to the setter (target zone 2-3m off net) "
            "to enable the chosen attack tempo."
        )
        if formation in ("three_person", "two_person"):
            transition = (
                "With a small receive, elite passers can run first-tempo "
                "off the pass - rehearse the middle quick out of receive."
            )
        return {
            "serve_read": serve_notes[serve],
            "platform_to_target": "Angle the platform to the setter target; hands together, balanced stance.",
            "transition_focus": transition,
            "passer_quality_note": (
                f"Passer quality is {passer_quality}; calibrate formation aggressiveness to match."
            ),
        }
