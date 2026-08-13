"""Shared decision-scoring helpers used across tactical tools.

Implements a weighted Multi-Criteria Decision Analysis (MCDA) model - the
explicit framework named in CLAUDE.md/PROJECT-detail.md 3.2 - so every tool
can cite "using a weighted MCDA scoring model" and show its work.
"""

from __future__ import annotations

from typing import Dict, List, Tuple


def weighted_mcda(scores: Dict[str, float], weights: Dict[str, float]) -> float:
    """Compute a weighted-sum MCDA score in [0, 1].

    ``scores`` maps criterion -> value in [0, 1].
    ``weights`` maps criterion -> weight (auto-normalized to sum to 1).
    """
    total_weight = sum(weights.values()) or 1.0
    normalized = {k: w / total_weight for k, w in weights.items()}
    acc = 0.0
    for crit, weight in normalized.items():
        acc += weight * scores.get(crit, 0.0)
    return max(0.0, min(1.0, acc))


def rank_options(
    options: List[Dict[str, float]],
    weights: Dict[str, float],
) -> List[Tuple[int, float]]:
    """Rank option dicts by MCDA score, descending. Returns (index, score)."""
    ranked = [(i, weighted_mcda(o, weights)) for i, o in enumerate(options)]
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def threshold_label(score: float, thresholds: Tuple[float, float, float]) -> str:
    """Map a [0,1] score to a qualitative band using 3 thresholds."""
    high, medium, low = thresholds
    if score >= high:
        return "high"
    if score >= medium:
        return "medium"
    if score >= low:
        return "low"
    return "very-low"


def level_value(level: str) -> float:
    """Map a low/medium/high qualitative level to a numeric value in [0,1]."""
    return {"low": 0.3, "medium": 0.6, "high": 0.9}.get(level, 0.5)
