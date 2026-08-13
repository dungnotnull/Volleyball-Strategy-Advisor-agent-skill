"""Property-based tests for the Volleyball Strategy Advisor's decision models.

Uses Hypothesis to prove invariants of the weighted MCDA scoring model and of
each tactical tool across randomly generated, schema-valid roster profiles:

Core MCDA (`tools/tactics/scoring.py`):
  * bounds: result always in [0, 1]
  * monotonicity: raising a criterion score never decreases the result
  * weight scale-invariance: scaling all weights by k > 0 leaves the result
  * determinism + boundary (all-0 -> 0, all-1 -> 1)
  * threshold_label bands are exhaustive & monotonic
  * rank_options is descending & the top is the argmax

Per-tool:
  * runs without error on any valid profile
  * every score in [0, 1]
  * selection consistency: the tool's recommended option equals the
    highest-scoring option from its own MCDA table (no mismatch)
  * best_band is one of {high, medium, low, very-low}
  * all emitted citations resolve to the canonical registry
  * RAG grounding attached & principles are verbatim from references/
  * output is JSON-serialisable
  * determinism: same input -> same recommendation & scores

Run:  python -m pytest tests/test_properties.py -q
      (or)  python tests/test_properties.py   # standalone fuzz fallback
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.tactics.scoring import weighted_mcda, rank_options, threshold_label
from tools.registry import build_default_registry
from tools.base import ToolContext
from tools.citations import KNOWN_CITATIONS, unknown_citations
from references import ReferencesLoader

try:
    from hypothesis import given, strategies as st, settings, HealthCheck

    _HAS_HYPOTHESIS = True
except Exception:  # pragma: no cover
    _HAS_HYPOTHESIS = False


_VALID_BANDS = {"high", "medium", "low", "very-low"}
_REGISTRY = build_default_registry()
_CTX = ToolContext()
_LOADER = ReferencesLoader()
_REAL_PRINCIPLES = set()
for _name in (
    "offensive_system",
    "serve_receive",
    "blocking",
    "defense_formations",
    "analytics_metrics",
    "periodization",
    "opponent_analysis",
):
    for _p in _LOADER.get(_name).principles():
        _REAL_PRINCIPLES.add(_p)


# --------------------------------------------------------------------------
# Strategies for schema-valid inputs
# --------------------------------------------------------------------------
_LEVEL = st.sampled_from(["low", "medium", "high"])
_TEMPO = st.sampled_from(["slow", "medium", "fast"])

offensive_system_strategy = st.fixed_dictionaries(
    {
        "roster_profile": st.fixed_dictionaries(
            {
                "setters_available": st.integers(1, 3),
                "setter_quality": _LEVEL,
                "hitter_depth": _LEVEL,
                "attack_tempo": _TEMPO,
                "team_level": st.sampled_from(["youth", "competitive", "elite"]),
            }
        ),
    }
)

serve_receive_strategy = st.fixed_dictionaries(
    {
        "passer_quality": _LEVEL,
        "opponent_serve": st.sampled_from(["float", "jump_topspin", "short", "hybrid"]),
        "libero_receiving": st.booleans(),
    }
)

blocking_strategy = st.fixed_dictionaries(
    {
        "blocker_capability": st.fixed_dictionaries(
            {
                "block_height": _LEVEL,
                "timing": _LEVEL,
                "court_awareness": _LEVEL,
            }
        ),
        "opponent_attack": st.fixed_dictionaries(
            {
                "attack_tempo": _TEMPO,
                "attack_diversity": _LEVEL,
                "setter_tendency": st.sampled_from(["predictable", "balanced", "deceptive"]),
            }
        ),
    }
)

defense_strategy = st.fixed_dictionaries(
    {
        "squad_profile": st.fixed_dictionaries(
            {
                "dig_skill": _LEVEL,
                "court_coverage": _LEVEL,
                "libero_quality": _LEVEL,
                "communication": _LEVEL,
            }
        ),
        "opponent_profile": st.fixed_dictionaries(
            {
                "attack_zones": st.sampled_from(
                    ["outside_heavy", "middle_heavy", "back_heavy", "balanced"]
                ),
                "tip_frequency": _LEVEL,
                "attack_tempo": _TEMPO,
            }
        ),
    }
)

analytics_strategy = st.fixed_dictionaries(
    {
        "metrics": st.fixed_dictionaries(
            {
                "side_out_percentage": st.floats(
                    min_value=0, max_value=100, allow_nan=False, allow_infinity=False
                ),
                "hitting_efficiency": st.floats(
                    min_value=-1, max_value=1, allow_nan=False, allow_infinity=False
                ),
                "reception_quality": st.floats(
                    min_value=0, max_value=100, allow_nan=False, allow_infinity=False
                ),
            }
        ),
        "tier": st.sampled_from(["youth", "competitive", "elite", "womens_elite"]),
    }
)

training_strategy = st.fixed_dictionaries(
    {
        "tactical_objective": st.sampled_from(
            [
                "offensive_system_execution",
                "serve_receive_passing",
                "blocking_scheme",
                "defense_coverage",
                "transition_offense",
                "serving_accuracy",
                "skill_acquisition",
            ]
        ),
        "week_in_cycle": st.integers(1, 16),
        "days_per_week": st.integers(1, 6),
        "match_day_offset": st.integers(1, 14),
        "squad_load_capacity": _LEVEL,
    }
)

opponent_strategy = st.fixed_dictionaries(
    {
        "opponent_tendencies": st.fixed_dictionaries(
            {
                "setter_tendency": st.sampled_from(["predictable", "balanced", "deceptive"]),
                "attack_distribution": st.sampled_from(
                    ["outside_heavy", "middle_heavy", "back_heavy", "balanced"]
                ),
                "serve_type": st.sampled_from(["float", "jump_topspin", "short", "hybrid"]),
                "block_readiness": _LEVEL,
                "tip_frequency": _LEVEL,
                "attack_tempo": _TEMPO,
            }
        ),
    }
)

TOOL_STRATEGIES = {
    "offensive_system": offensive_system_strategy,
    "serve_receive": serve_receive_strategy,
    "blocking": blocking_strategy,
    "defense": defense_strategy,
    "analytics": analytics_strategy,
    "training": training_strategy,
    "opponent": opponent_strategy,
}


# --------------------------------------------------------------------------
# Core MCDA model invariants
# --------------------------------------------------------------------------
def test_mcda_bounds():
    if not _HAS_HYPOTHESIS:
        _fuzz_bounds()
        return

    @given(
        st.dictionaries(
            st.text(min_size=1, max_size=8, alphabet=st.characters(whitelist_categories=("Ll",))),
            st.floats(min_value=0, max_value=1, allow_nan=False, allow_infinity=False),
            min_size=1,
        ),
        st.dictionaries(
            st.text(min_size=1, max_size=8, alphabet=st.characters(whitelist_categories=("Ll",))),
            st.floats(min_value=0, max_value=1e6, allow_nan=False, allow_infinity=False),
            min_size=1,
        ),
    )
    @settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
    def _inner(scores, weights):
        result = weighted_mcda(scores, weights)
        assert 0.0 <= result <= 1.0

    _inner()


def _fuzz_bounds():
    rng = random.Random(20260810)
    for _ in range(300):
        keys = [f"k{i}" for i in range(rng.randint(1, 4))]
        scores = {k: rng.random() for k in keys}
        weights = {k: rng.random() * 1e3 for k in keys}
        r = weighted_mcda(scores, weights)
        assert 0.0 <= r <= 1.0, r


def test_mcda_monotonicity():
    rng = random.Random(7)
    for _ in range(500):
        keys = [f"k{i}" for i in range(rng.randint(1, 5))]
        scores = {k: rng.random() for k in keys}
        weights = {k: rng.random() for k in keys}
        base = weighted_mcda(scores, weights)
        crit = rng.choice(keys)
        raised = dict(scores)
        raised[crit] = min(1.0, scores[crit] + 0.01)
        assert weighted_mcda(raised, weights) >= base - 1e-12


def test_mcda_weight_scale_invariance():
    rng = random.Random(11)
    for _ in range(300):
        keys = [f"k{i}" for i in range(rng.randint(1, 4))]
        scores = {k: rng.random() for k in keys}
        weights = {k: rng.random() + 1e-6 for k in keys}
        k = rng.uniform(0.01, 1000.0)
        assert (
            abs(
                weighted_mcda(scores, weights)
                - weighted_mcda(scores, {c: w * k for c, w in weights.items()})
            )
            < 1e-9
        )


def test_mcda_boundaries():
    keys = ["a", "b", "c"]
    weights = {"a": 0.5, "b": 0.3, "c": 0.2}
    assert weighted_mcda({k: 0.0 for k in keys}, weights) == 0.0
    assert abs(weighted_mcda({k: 1.0 for k in keys}, weights) - 1.0) < 1e-9


def test_threshold_label_exhaustive_and_monotonic():
    t = (0.75, 0.55, 0.35)
    prev = None
    for i in range(0, 1001):
        s = i / 1000.0
        label = threshold_label(s, t)
        assert label in _VALID_BANDS
        rank = {"very-low": 0, "low": 1, "medium": 2, "high": 3}[label]
        if prev is not None:
            assert rank >= prev
        prev = rank


def test_rank_options_descending_and_argmax():
    rng = random.Random(3)
    weights = {"x": 0.5, "y": 0.5}
    for _ in range(200):
        opts = [{"x": rng.random(), "y": rng.random()} for _ in range(rng.randint(1, 6))]
        ranked = rank_options(opts, weights)
        scores = [s for _, s in ranked]
        assert scores == sorted(scores, reverse=True)
        per = [weighted_mcda(o, weights) for o in opts]
        assert ranked[0][0] == per.index(max(per))
        assert abs(ranked[0][1] - max(per)) < 1e-9


# --------------------------------------------------------------------------
# Per-tool property tests
# --------------------------------------------------------------------------
def _run_tool(tool_name, payload):
    return _REGISTRY.require(tool_name).run(dict(payload), _CTX)


def _top_label(options):
    return max(options, key=lambda o: o["score"])["label"]


def _selection_consistency(tool_name, out, recommended):
    options = out.get("scoring", {}).get("options", [])
    assert options, f"{tool_name}: no scored options"
    for o in options:
        assert 0.0 <= o["score"] <= 1.0, f"{tool_name}: score out of range {o}"
    assert recommended == _top_label(options), (
        f"{tool_name}: recommended {recommended!r} != top option {_top_label(options)!r}"
    )


def _citations_known(tool_name, out):
    for c in out.get("citations", []):
        assert c in KNOWN_CITATIONS.values(), f"{tool_name}: unknown citation {c!r}"
        assert not unknown_citations([c])


def _grounding_verbatim(tool_name, out):
    g = out.get("grounding")
    if not g:
        return
    for p in g.get("retrieved_principles", []):
        assert p["principle"] in _REAL_PRINCIPLES, f"{tool_name}: fabricated grounding principle"


def _determinism(tool_name, payload):
    a = _run_tool(tool_name, payload)
    b = _run_tool(tool_name, payload)
    a_opts = a.get("scoring", {}).get("options")
    b_opts = b.get("scoring", {}).get("options")
    if a_opts is not None and b_opts is not None:
        assert [o["label"] for o in a_opts] == [o["label"] for o in b_opts]
        assert [round(o["score"], 6) for o in a_opts] == [round(o["score"], 6) for o in b_opts]
    return a, b


def _gen(tool_name):
    rng = random.Random(hash(tool_name) & 0xFFFF)
    L = ["low", "medium", "high"]
    T = ["slow", "medium", "fast"]
    if tool_name == "offensive_system":
        return {
            "roster_profile": {
                "setters_available": rng.randint(1, 3),
                "setter_quality": rng.choice(L),
                "hitter_depth": rng.choice(L),
                "attack_tempo": rng.choice(T),
                "team_level": rng.choice(["youth", "competitive", "elite"]),
            }
        }
    if tool_name == "serve_receive":
        return {
            "passer_quality": rng.choice(L),
            "opponent_serve": rng.choice(["float", "jump_topspin", "short", "hybrid"]),
            "libero_receiving": rng.choice([True, False]),
        }
    if tool_name == "blocking":
        return {
            "blocker_capability": {
                k: rng.choice(L) for k in ["block_height", "timing", "court_awareness"]
            },
            "opponent_attack": {
                "attack_tempo": rng.choice(T),
                "attack_diversity": rng.choice(L),
                "setter_tendency": rng.choice(["predictable", "balanced", "deceptive"]),
            },
        }
    if tool_name == "defense":
        return {
            "squad_profile": {
                k: rng.choice(L)
                for k in ["dig_skill", "court_coverage", "libero_quality", "communication"]
            },
            "opponent_profile": {
                "attack_zones": rng.choice(
                    ["outside_heavy", "middle_heavy", "back_heavy", "balanced"]
                ),
                "tip_frequency": rng.choice(L),
                "attack_tempo": rng.choice(T),
            },
        }
    if tool_name == "analytics":
        return {
            "metrics": {
                "side_out_percentage": rng.uniform(0, 100),
                "hitting_efficiency": rng.uniform(-1, 1),
                "reception_quality": rng.uniform(0, 100),
            },
            "tier": rng.choice(["youth", "competitive", "elite", "womens_elite"]),
        }
    if tool_name == "training":
        return {
            "tactical_objective": rng.choice(
                [
                    "offensive_system_execution",
                    "serve_receive_passing",
                    "blocking_scheme",
                    "defense_coverage",
                    "transition_offense",
                    "serving_accuracy",
                    "skill_acquisition",
                ]
            ),
            "week_in_cycle": rng.randint(1, 16),
            "days_per_week": rng.randint(1, 6),
            "match_day_offset": rng.randint(1, 14),
            "squad_load_capacity": rng.choice(L),
        }
    if tool_name == "opponent":
        return {
            "opponent_tendencies": {
                "setter_tendency": rng.choice(["predictable", "balanced", "deceptive"]),
                "attack_distribution": rng.choice(
                    ["outside_heavy", "middle_heavy", "back_heavy", "balanced"]
                ),
                "serve_type": rng.choice(["float", "jump_topspin", "short", "hybrid"]),
                "block_readiness": rng.choice(L),
                "tip_frequency": rng.choice(L),
                "attack_tempo": rng.choice(T),
            }
        }
    raise AssertionError(tool_name)


def _property_over(tool_name, n=80, check=None):
    for _ in range(n):
        payload = _gen(tool_name)
        out = _run_tool(tool_name, payload)
        json.dumps(out)
        _citations_known(tool_name, out)
        if "grounding" in out:
            _grounding_verbatim(tool_name, out)
        _determinism(tool_name, payload)
        if check is not None:
            check(tool_name, out)


def _check_offensive_system(t, out):
    _selection_consistency(t, out, out["recommended_system"])
    assert out["scoring"]["best_band"] in _VALID_BANDS


def _check_serve_receive(t, out):
    _selection_consistency(t, out, out["recommended_formation"])
    assert out["scoring"]["best_band"] in _VALID_BANDS


def _check_blocking(t, out):
    _selection_consistency(t, out, out["recommended_scheme"])
    assert out["scoring"]["best_band"] in _VALID_BANDS


def _check_defense(t, out):
    _selection_consistency(t, out, out["recommended_formation"])
    assert out["scoring"]["best_band"] in _VALID_BANDS


def _check_analytics(t, out):
    assert 0.0 <= out["performance_score"] <= 1.0
    for band in out["bands"].values():
        assert band in _VALID_BANDS
    assert isinstance(out["findings"], list) and out["findings"]


def _check_training(t, out):
    for day in out["microcycle"]:
        assert 0.0 <= day["target_rpe"] <= 1.0
        assert 0.0 <= day["contact_load"] <= 1.0
    assert 0.0 <= out["load_profile"]["weekly_intensity_avg"] <= 1.0
    assert out["periodization_phase"] in {
        "accumulation",
        "intensification",
        "realization",
        "recovery",
    }


def _check_opponent(t, out):
    for adj in out["exploitable_adjustments"]:
        assert adj["priority"] in {"high", "medium", "low"}
        assert adj["area"] and adj["adjustment"]
    assert isinstance(out["priority_adjustments"], list)


_TOOL_CHECKS = [
    ("offensive_system", offensive_system_strategy, _check_offensive_system),
    ("serve_receive", serve_receive_strategy, _check_serve_receive),
    ("blocking", blocking_strategy, _check_blocking),
    ("defense", defense_strategy, _check_defense),
    ("analytics", analytics_strategy, _check_analytics),
    ("training", training_strategy, _check_training),
    ("opponent", opponent_strategy, _check_opponent),
]


def _body(tool_name, check, payload):
    out = _run_tool(tool_name, payload)
    json.dumps(out)
    _citations_known(tool_name, out)
    if "grounding" in out:
        _grounding_verbatim(tool_name, out)
    _determinism(tool_name, payload)
    check(tool_name, out)


def _make_tool_test(tool_name, strategy, check, n=80):
    if _HAS_HYPOTHESIS:

        @given(payload=strategy)
        @settings(
            max_examples=n,
            deadline=None,
            suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        )
        def _test(payload):
            _body(tool_name, check, payload)

        _test.__name__ = f"test_{tool_name}_properties"
        return _test

    def _test_fuzz():
        _property_over(tool_name, n, check)

    _test_fuzz.__name__ = f"test_{tool_name}_properties"
    return _test_fuzz


for _name, _strat, _check in _TOOL_CHECKS:
    globals()[f"test_{_name}_properties"] = _make_tool_test(_name, _strat, _check)


if __name__ == "__main__":
    mod = sys.modules[__name__]
    fns = [v for k, v in sorted(vars(mod).items()) if k.startswith("test_") and callable(v)]
    failures = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            import traceback

            traceback.print_exc()
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(fns) - failures}/{len(fns)} passed")
    sys.exit(0 if failures == 0 else 1)
