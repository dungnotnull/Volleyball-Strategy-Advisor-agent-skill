"""Performance-analytics tool - side-out %, hitting efficiency, reception quality.

Grounded in side-out and point-scoring efficiency analytics (Palao, Santos &
Urena 2004; Zetou et al. 2007; Fellingham et al. 2004; Castro, Souza & Mesquita
2011; Mesquita & Cesar 2007; Sheppard, Gabbett & Stanganelli 2009). Evaluates
play using weighted MCDA over core KPIs and returns a structured performance memo.
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..citations import KNOWN_CITATIONS as KC
from ..base import Tool, ToolContext
from .scoring import weighted_mcda, threshold_label


class AnalyticsTool(Tool):
    name = "analytics"
    description = (
        "Apply performance-analytics metrics (side-out percentage, hitting "
        "efficiency, reception quality) to evaluate play and surface exploitable gaps."
    )
    category = "tactics.analytics"
    requires_flags = ["enable_metrics_evaluation"]
    input_schema = {
        "type": "object",
        "required": ["metrics"],
        "properties": {
            "metrics": {
                "type": "object",
                "required": ["side_out_percentage", "hitting_efficiency", "reception_quality"],
                "properties": {
                    "side_out_percentage": {"type": "number", "minimum": 0, "maximum": 100},
                    "hitting_efficiency": {"type": "number", "minimum": -1, "maximum": 1},
                    "reception_quality": {"type": "number", "minimum": 0, "maximum": 100},
                    "kill_percentage": {"type": "number", "minimum": 0, "maximum": 100},
                    "ace_error_differential": {"type": "number"},
                    "block_stuff_rate": {"type": "number", "minimum": 0, "maximum": 100},
                },
            },
            "weights": {
                "type": "object",
                "properties": {
                    "side_out_percentage": {"type": "number"},
                    "hitting_efficiency": {"type": "number"},
                    "reception_quality": {"type": "number"},
                },
            },
            "tier": {"type": "string", "enum": ["youth", "competitive", "elite", "womens_elite"]},
        },
    }
    output_schema = {
        "type": "object",
        "required": ["performance_score", "bands", "methodology"],
        "properties": {
            "performance_score": {"type": "number"},
            "bands": {"type": "object"},
            "findings": {"type": "array", "items": {"type": "object"}},
            "scoring": {"type": "object"},
            "rationale": {"type": "string"},
            "methodology": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "guardrails": {"type": "array", "items": {"type": "string"}},
        },
    }

    # Normalisation anchors by competition tier (elite mens as default).
    _ANCHORS = {
        "elite": {
            "side_out_percentage": {"low": 45, "mid": 58, "high": 68},
            "hitting_efficiency": {"low": 0.15, "mid": 0.32, "high": 0.45},
            "reception_quality": {"low": 45, "mid": 62, "high": 75},
        },
        "competitive": {
            "side_out_percentage": {"low": 40, "mid": 52, "high": 62},
            "hitting_efficiency": {"low": 0.10, "mid": 0.25, "high": 0.38},
            "reception_quality": {"low": 40, "mid": 55, "high": 70},
        },
        "womens_elite": {
            "side_out_percentage": {"low": 42, "mid": 55, "high": 66},
            "hitting_efficiency": {"low": 0.12, "mid": 0.28, "high": 0.42},
            "reception_quality": {"low": 45, "mid": 60, "high": 74},
        },
        "youth": {
            "side_out_percentage": {"low": 35, "mid": 45, "high": 55},
            "hitting_efficiency": {"low": 0.05, "mid": 0.18, "high": 0.30},
            "reception_quality": {"low": 35, "mid": 50, "high": 65},
        },
    }

    @staticmethod
    def _norm_band(value: float, anchors: Dict[str, float]) -> float:
        """Normalise a higher-is-better metric to [0,1] via low/mid/high anchors."""
        low, mid, high = anchors["low"], anchors["mid"], anchors["high"]
        if value <= low:
            return 0.2
        if value >= high:
            return 1.0
        if value <= mid:
            return 0.2 + 0.4 * (value - low) / (mid - low)
        return 0.6 + 0.4 * (value - mid) / (high - mid)

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        m = payload["metrics"]
        tier = payload.get("tier", "elite")
        anchors = self._ANCHORS.get(tier, self._ANCHORS["elite"])
        weights = payload.get(
            "weights",
            {
                "side_out_percentage": 0.35,
                "hitting_efficiency": 0.35,
                "reception_quality": 0.30,
            },
        )

        norm = {
            "side_out_percentage": self._norm_band(
                m["side_out_percentage"], anchors["side_out_percentage"]
            ),
            "hitting_efficiency": self._norm_band(
                m["hitting_efficiency"], anchors["hitting_efficiency"]
            ),
            "reception_quality": self._norm_band(
                m["reception_quality"], anchors["reception_quality"]
            ),
        }
        score = weighted_mcda(norm, weights)
        bands = {
            "side_out_percentage": threshold_label(norm["side_out_percentage"], (0.8, 0.55, 0.3)),
            "hitting_efficiency": threshold_label(norm["hitting_efficiency"], (0.8, 0.55, 0.3)),
            "reception_quality": threshold_label(norm["reception_quality"], (0.8, 0.55, 0.3)),
            "composite": threshold_label(score, (0.8, 0.55, 0.3)),
        }

        findings: List[Dict[str, Any]] = []
        if norm["side_out_percentage"] < 0.5:
            findings.append(
                {
                    "metric": "side_out_percentage",
                    "issue": "Side-out conversion below mid-band; points conceded on receive.",
                    "action": "Improve reception quality and first-ball attack tempo; drill side-out sequences.",
                }
            )
        if norm["hitting_efficiency"] < 0.5:
            findings.append(
                {
                    "metric": "hitting_efficiency",
                    "issue": "Attack efficiency under mid-band (too many errors / low kill rate).",
                    "action": "Reduce attack errors; raise setter-hitter tempo; target high-percentage zones.",
                }
            )
        if norm["reception_quality"] < 0.5:
            findings.append(
                {
                    "metric": "reception_quality",
                    "issue": "Reception quality under mid-band; offence continuation degraded.",
                    "action": "Reinforce platform technique and serve-receive formation; libero passing load.",
                }
            )
        if m.get("ace_error_differential") is not None and m["ace_error_differential"] < 0:
            findings.append(
                {
                    "metric": "ace_error_differential",
                    "issue": "More serving errors than aces; negative serve value.",
                    "action": "Tune serve aggression to capability; prioritise location over power.",
                }
            )
        if m.get("kill_percentage") is not None and m["kill_percentage"] < 40:
            findings.append(
                {
                    "metric": "kill_percentage",
                    "issue": "Low kill percentage; attack terminating poorly.",
                    "action": "Vary attack tempo and zones; exploit opponent block/defence weaknesses.",
                }
            )
        if not findings:
            findings.append(
                {
                    "metric": "composite",
                    "issue": "No structural red flags detected.",
                    "action": "Maintain current emphasis; track trend over the next 2-3 matches.",
                }
            )

        rationale = (
            f"Using a weighted MCDA scoring model over normalised side-out "
            f"percentage, hitting efficiency, and reception quality (tier "
            f"{tier}, weights {weights}), composite performance = "
            f"{score:.2f} ({bands['composite']})."
        )

        return {
            "performance_score": round(score, 3),
            "bands": bands,
            "findings": findings,
            "scoring": {
                "method": "weighted MCDA",
                "weights": weights,
                "tier": tier,
                "normalised": {k: round(v, 3) for k, v in norm.items()},
            },
            "rationale": rationale,
            "methodology": "Side-out and point-scoring efficiency analytics (volleyball sabermetrics)",
            "citations": [
                KC["palao_santos_urena_2004"],
                KC["zetou_2007"],
                KC["fellingham_vaughan_2004"],
                KC["castro_souza_mesquita_2011"],
                KC["mesquita_cesar_2007"],
                KC["sheppard_gabbett_stanganelli_2009"],
                KC["hughes_franks_2004"],
            ],
            "guardrails": [
                "Single-match KPIs are noisy; evaluate trends over multiple matches.",
                "Normalisation anchors are tier-specific; recalibrate for the competition level.",
                "Combine aggregate KPIs with positional context (setter, pin, middle) before over-reading.",
                "Match context (scoreline, opponent, location) shifts KPI values; normalise before comparing.",
            ],
        }
