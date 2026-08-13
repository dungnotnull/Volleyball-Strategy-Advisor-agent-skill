"""Blocking-scheme tool - read vs commit blocking with trade-off analysis.

Grounded in blocking-scheme theory (Beal 1989; Palao, Santos & Urena 2007 on
the setter's position on the block; Afonso et al. 2010 attack-tempo
determinants; USAV CAP 2020). Scores read/commit/hybrid schemes via MCDA.
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..schemas import DECISION_SCORING_SCHEMA, GROUNDING_SCHEMA
from ..base import Tool, ToolContext
from .scoring import weighted_mcda, threshold_label, level_value


class BlockingTool(Tool):
    name = "blocking"
    description = (
        "Design blocking-scheme strategy (read blocking, commit blocking, "
        "hybrid) and evaluate trade-offs against blocker capability and the "
        "opponent attack profile."
    )
    category = "tactics.defense"
    input_schema = {
        "type": "object",
        "required": ["blocker_capability", "opponent_attack"],
        "properties": {
            "blocker_capability": {
                "type": "object",
                "required": ["block_height", "timing"],
                "properties": {
                    "block_height": {"type": "string", "enum": ["low", "medium", "high"]},
                    "timing": {"type": "string", "enum": ["low", "medium", "high"]},
                    "court_awareness": {"type": "string", "enum": ["low", "medium", "high"]},
                },
            },
            "opponent_attack": {
                "type": "object",
                "required": ["attack_tempo", "setter_tendency"],
                "properties": {
                    "attack_tempo": {"type": "string", "enum": ["slow", "medium", "fast"]},
                    "attack_diversity": {"type": "string", "enum": ["low", "medium", "high"]},
                    "setter_tendency": {
                        "type": "string",
                        "enum": ["predictable", "balanced", "deceptive"],
                    },
                },
            },
        },
    }
    output_schema = {
        "type": "object",
        "required": ["recommended_scheme", "scheme_config", "scoring", "methodology"],
        "properties": {
            "recommended_scheme": {"type": "string"},
            "scheme_config": {"type": "object"},
            "trade_offs": {"type": "object"},
            "scoring": DECISION_SCORING_SCHEMA,
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
            "grounding": GROUNDING_SCHEMA,
        },
    }

    _SCHEMES = {
        "read_blocking": {
            "positioning_accuracy": 0.7,
            "deception_resistance": 0.9,
            "bluff_discouragement": 0.55,
            "tempo_match_fast": 0.35,
            "tempo_match_slow": 0.9,
            "awareness_demand": 0.85,
            "timing_demand": 0.65,
            "description": (
                "Blockers read the setter and hitter, then react. Best vs "
                "deceptive/balanced setters and diverse attacks; demands high "
                "court awareness."
            ),
        },
        "commit_blocking": {
            "positioning_accuracy": 0.85,
            "deception_resistance": 0.4,
            "bluff_discouragement": 0.9,
            "tempo_match_fast": 0.85,
            "tempo_match_slow": 0.5,
            "awareness_demand": 0.45,
            "timing_demand": 0.8,
            "description": (
                "Blocker commits early to a likely hitter. Strong vs fast tempo "
                "and predictable setters; vulnerable to setter dump / back-row / overloads."
            ),
        },
        "hybrid_read_commit": {
            "positioning_accuracy": 0.78,
            "deception_resistance": 0.7,
            "bluff_discouragement": 0.75,
            "tempo_match_fast": 0.7,
            "tempo_match_slow": 0.7,
            "awareness_demand": 0.7,
            "timing_demand": 0.72,
            "description": (
                "Middle reads the setter; outside commits situationally to the "
                "high-frequency attacker. Balances read and commit; needs clear triggers."
            ),
        },
    }

    _TEMPO_MATCH_KEY = {
        "slow": "tempo_match_slow",
        "fast": "tempo_match_fast",
        "medium": "tempo_match_fast",
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        cap = payload["blocker_capability"]
        atk = payload["opponent_attack"]
        height = level_value(cap["block_height"])
        timing = level_value(cap["timing"])
        awareness = level_value(cap.get("court_awareness", "medium"))
        tempo = atk["attack_tempo"]
        diversity = level_value(atk.get("attack_diversity", "medium"))
        setter_tendency = atk["setter_tendency"]

        tempo_key = self._TEMPO_MATCH_KEY[tempo]
        candidates: List[Dict[str, Any]] = []
        for name, base in self._SCHEMES.items():
            entry = {k: v for k, v in base.items() if isinstance(v, float)}
            entry["label"] = name
            entry["tempo_match"] = base[tempo_key]
            # Capability match: blocker capability vs scheme demands.
            entry["capability_match"] = weighted_mcda(
                {
                    "awareness": 1 - abs(awareness - base["awareness_demand"]),
                    "timing": 1 - abs(timing - base["timing_demand"]),
                    "height": min(1.0, height / 0.7),  # height generally helps
                },
                {"awareness": 0.4, "timing": 0.35, "height": 0.25},
            )
            # Setter-tendency match.
            tend_match = {
                "predictable": {
                    "read_blocking": 0.5,
                    "commit_blocking": 0.95,
                    "hybrid_read_commit": 0.8,
                },
                "balanced": {
                    "read_blocking": 0.85,
                    "commit_blocking": 0.6,
                    "hybrid_read_commit": 0.85,
                },
                "deceptive": {
                    "read_blocking": 0.95,
                    "commit_blocking": 0.3,
                    "hybrid_read_commit": 0.65,
                },
            }[setter_tendency]
            entry["setter_tendency_match"] = tend_match[name]
            # Attack diversity: high diversity favours read.
            entry["diversity_match"] = 1 - abs(diversity - base["deception_resistance"])
            candidates.append(entry)

        weights = {
            "positioning_accuracy": 0.2,
            "deception_resistance": 0.15,
            "bluff_discouragement": 0.1,
            "tempo_match": 0.2,
            "capability_match": 0.15,
            "setter_tendency_match": 0.15,
            "diversity_match": 0.05,
        }
        for c in candidates:
            c["score"] = weighted_mcda({k: c[k] for k in weights}, weights)
        candidates.sort(key=lambda x: x["score"], reverse=True)
        best = candidates[0]
        band = threshold_label(best["score"], (0.7, 0.55, 0.35))

        trade_offs = {
            "vs_fast_tempo": (
                "Commit blocking gets the blocker in place against fast tempo; "
                "read blocking may be late."
            ),
            "vs_deceptive_setter": (
                "Read blocking resists setter deception; commit blocking is "
                "vulnerable to dumps, back-row, and overloads."
            ),
            "vs_predictable_setter": (
                "Commit blocking punishes predictable distribution; maximises seal."
            ),
            "selected_trade_offs": self._selected_trade_offs(
                best["label"], tempo, setter_tendency, diversity
            ),
        }

        rationale = (
            f"Using a weighted MCDA scoring model over positioning-accuracy, "
            f"deception-resistance, bluff-discouragement, tempo-match, "
            f"capability-match, setter-tendency-match, and diversity-match criteria "
            f"(weights {weights}), the '{best['label']}' scheme scored "
            f"{best['score']:.2f} ({band}) against a {tempo}-tempo, "
            f"{setter_tendency} setter."
        )

        return {
            "recommended_scheme": best["label"],
            "scheme_config": {
                "scheme": best["label"],
                "description": self._SCHEMES[best["label"]]["description"],
                "blocker_capability": {
                    "block_height": cap["block_height"],
                    "timing": cap["timing"],
                    "court_awareness": cap.get("court_awareness", "medium"),
                },
                "opponent_attack": atk,
                "middle_blocker_role": self._middle_role(best["label"]),
                "communication_trigger": (
                    "Setter-contact read call (e.g. 'go' / 'hold') to coordinate the double block."
                ),
            },
            "trade_offs": trade_offs,
            "scoring": {
                "method": "weighted MCDA",
                "weights": weights,
                "options": [
                    {"label": c["label"], "score": round(c["score"], 3)} for c in candidates
                ],
                "best_band": band,
            },
            "rationale": rationale,
            "methodology": "Blocking-scheme theory (read vs. commit blocking)",
            "citations": [
                KC["beal_1989"],
                KC["palao_santos_urena_2007"],
                KC["afonso_mesquita_marcelino_silva_2010"],
                KC["usav_cap_2020"],
                KC["kenny_gregory_2016"],
            ],
            "guardrails": [
                "Commit blocking is vulnerable to setter dump and back-row attacks; rehearse coverage.",
                "Read blocking demands high court awareness and late timing; fatigue degrades it.",
                "Penetration (hands across the net) must stay legal; respect the centre-line rule.",
                "Treat as a planning aid; confirm against attack-scouting data.",
            ],
        }

    @staticmethod
    def _middle_role(scheme: str) -> str:
        if scheme == "read_blocking":
            return "Middle reads setter, moves to join the outside double; prioritises positioning."
        if scheme == "commit_blocking":
            return "Middle commits early to the most-likely hitter to seal the attack angle."
        return "Middle reads the setter; commits to the high-frequency attacker when the trigger fires."

    @staticmethod
    def _selected_trade_offs(
        label: str, tempo: str, setter_tendency: str, diversity: float
    ) -> List[str]:
        notes: List[str] = []
        if label == "commit_blocking":
            notes.append("High seal gained; vulnerable to setter dump and back-row / overload.")
            if setter_tendency == "deceptive":
                notes.append(
                    "Opponent setter is deceptive - commit is risky; consider hybrid or read."
                )
            if diversity > 0.6:
                notes.append(
                    "Attack diversity is high - commit may target the wrong hitter; rehearse reads."
                )
        elif label == "read_blocking":
            notes.append("Deception-resistance gained; requires late, well-timed penetration.")
            if tempo == "fast":
                notes.append(
                    "Opponent tempo is fast - read may arrive late; front the middle quick early."
                )
        else:
            notes.append("Hybrid balances seal and deception; demands clear, rehearsed triggers.")
        return notes
