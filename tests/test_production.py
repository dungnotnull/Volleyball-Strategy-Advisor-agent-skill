"""Production-grade edge-case tests for the Volleyball Strategy Advisor skill.

Run with:  python -m pytest tests/ -q   or   python tests/test_production.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import reload_settings
from tools.registry import build_default_registry
from tools.router import Router
from tools.runner import advise
from tools.base import ToolContext, ToolError
from tools.citations import KNOWN_CITATIONS, unknown_citations, count as cite_count
from tools.tactics.scoring import weighted_mcda, threshold_label


def _ctx() -> ToolContext:
    return ToolContext()


def test_citation_registry_has_20_plus():
    assert cite_count() >= 20, cite_count()


def test_all_tool_citations_are_known():
    r = build_default_registry()
    ctx = _ctx()
    samples = {
        "offensive_system": {
            "roster_profile": {
                "setters_available": 2,
                "setter_quality": "high",
                "hitter_depth": "high",
                "attack_tempo": "fast",
            }
        },
        "serve_receive": {"passer_quality": "high", "opponent_serve": "float"},
        "blocking": {
            "blocker_capability": {
                "block_height": "high",
                "timing": "high",
                "court_awareness": "high",
            },
            "opponent_attack": {
                "attack_tempo": "fast",
                "attack_diversity": "low",
                "setter_tendency": "predictable",
            },
        },
        "defense": {
            "squad_profile": {"dig_skill": "high", "court_coverage": "high"},
            "opponent_profile": {"attack_zones": "outside_heavy", "tip_frequency": "low"},
        },
        "analytics": {
            "metrics": {
                "side_out_percentage": 60,
                "hitting_efficiency": 0.32,
                "reception_quality": 65,
            }
        },
        "training": {
            "tactical_objective": "offensive_system_execution",
            "week_in_cycle": 1,
            "days_per_week": 3,
            "match_day_offset": 7,
        },
        "opponent": {
            "opponent_tendencies": {
                "setter_tendency": "predictable",
                "attack_distribution": "outside_heavy",
            }
        },
    }
    for name in r.names():
        tool = r.get(name)
        if name not in samples:
            continue
        out = tool(samples[name], ctx)
        for c in out.get("citations", []):
            assert c in KNOWN_CITATIONS.values(), f"{name}: unknown citation {c!r}"


def test_scoring_determinism():
    scores = {"a": 0.8, "b": 0.2}
    weights = {"a": 0.5, "b": 0.5}
    assert weighted_mcda(scores, weights) == weighted_mcda(scores, weights)
    assert abs(weighted_mcda(scores, weights) - 0.5) < 1e-9


def test_scoring_clamps_unit_interval():
    weights = {"x": 1.0}
    assert weighted_mcda({"x": 5.0}, weights) == 1.0
    assert weighted_mcda({"x": -3.0}, weights) == 0.0


def test_threshold_label_bands():
    t = (0.75, 0.55, 0.35)
    assert threshold_label(0.9, t) == "high"
    assert threshold_label(0.6, t) == "medium"
    assert threshold_label(0.4, t) == "low"
    assert threshold_label(0.1, t) == "very-low"


def test_schema_rejects_bad_enums():
    r = build_default_registry()
    tool = r.require("offensive_system")
    bad = {
        "roster_profile": {"setters_available": 2, "setter_quality": "huge", "hitter_depth": "high"}
    }
    try:
        tool.validate_input(bad)
        assert False, "should reject bad enum"
    except ToolError:
        pass


def test_schema_rejects_missing_required():
    r = build_default_registry()
    tool = r.require("analytics")
    try:
        tool.validate_input({"metrics": {"side_out_percentage": 60}})
        assert False, "should reject missing required"
    except ToolError:
        pass


def test_offensive_system_single_setter_excludes_6_2_4_2():
    r = build_default_registry()
    ctx = _ctx()
    tool = r.require("offensive_system")
    out = tool(
        {
            "roster_profile": {
                "setters_available": 1,
                "setter_quality": "high",
                "hitter_depth": "medium",
                "attack_tempo": "fast",
            }
        },
        ctx,
    )
    assert out["recommended_system"] == "5-1"
    feasible = set(out["scoring"]["feasible_systems"])
    assert feasible == {"5-1"}


def test_guardrail_disclaimer_when_enforced():
    r = build_default_registry()
    ctx = _ctx()
    g = r.require("guardrail")
    out = g({"tool_output": {"methodology": "x"}, "add_disclaimer": True}, ctx)
    assert "disclaimer" in out["guarded_output"]
    assert out["guarded_output"]["guardrails"]


def test_guardrail_disabled_when_flag_off():
    import os

    os.environ["VOLLEYBALL_FLAG_GUARDRAILS"] = "false"
    try:
        reload_settings()
        r = build_default_registry()
        ctx = _ctx()
        g = r.require("guardrail")
        out = g({"tool_output": {}, "add_disclaimer": True}, ctx)
        assert out["disclaimer"] == ""
        assert out["guardrails"] == []
    finally:
        os.environ.pop("VOLLEYBALL_FLAG_GUARDRAILS", None)
        reload_settings()


def test_analytics_finds_actionable_gap():
    r = build_default_registry()
    ctx = _ctx()
    tool = r.require("analytics")
    out = tool(
        {
            "metrics": {
                "side_out_percentage": 38,
                "hitting_efficiency": 0.05,
                "reception_quality": 38,
            }
        },
        ctx,
    )
    findings = {f["metric"] for f in out["findings"]}
    assert {"side_out_percentage", "hitting_efficiency", "reception_quality"}.issubset(findings)


def test_training_taper_near_match_day():
    r = build_default_registry()
    ctx = _ctx()
    tool = r.require("training")
    out = tool(
        {
            "tactical_objective": "offensive_system_execution",
            "week_in_cycle": 1,
            "days_per_week": 3,
            "match_day_offset": 7,
        },
        ctx,
    )
    assert out["microcycle"][-1]["target_rpe"] <= 0.7


def test_router_drops_plan_when_specialists_selected():
    r = build_default_registry()
    router = Router(r)
    decision = router.route(
        "Build a complete game plan: offense, serve receive, blocking, defense and opponent analysis",
        _ctx(),
    )
    tools = {rt.tool for rt in decision.selected}
    specialists = tools - {"plan"}
    if len(specialists) >= 2:
        assert "plan" not in tools


def test_runtime_emits_methodology_and_guardrails():
    result = advise(
        "Recommend a blocking scheme against a fast predictable setter",
        roster_profile={
            "block_height": "high",
            "block_timing": "high",
            "court_awareness": "high",
            "opp_attack_tempo": "fast",
            "opp_setter_tendency": "predictable",
            "opp_attack_diversity": "low",
        },
    )
    sec = result["sections"]["blocking"]
    assert sec["methodology"]
    assert sec["citations"]
    assert result["disclaimer"]
    assert not unknown_citations(sec["citations"])


def test_json_serialisable_output():
    result = advise(
        "Design an offensive system",
        roster_profile={"setters_available": 2, "setter_quality": "high", "hitter_depth": "high"},
    )
    json.dumps(result)


if __name__ == "__main__":
    mod = sys.modules[__name__]
    fns = [v for k, v in sorted(vars(mod).items()) if k.startswith("test_") and callable(v)]
    failures = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:
            failures += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(fns) - failures}/{len(fns)} passed")
    sys.exit(0 if failures == 0 else 1)
