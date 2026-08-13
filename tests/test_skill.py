"""Unit + integration tests for the Volleyball Strategy Advisor skill.

Run with:  python -m pytest tests/ -q
Or fallback (no pytest):  python tests/test_skill.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import get_settings, reload_settings
from config.schema import SkillConfigSchema
from tools.registry import build_default_registry
from tools.router import Router
from tools.runner import advise
from tools.base import ToolContext, ToolError
from references import ReferencesLoader


def _ctx() -> ToolContext:
    return ToolContext()


# --- config -------------------------------------------------------------


def test_settings_defaults():
    s = get_settings()
    assert s.llm.model
    assert 0 <= s.llm.temperature <= 2
    assert SkillConfigSchema.validate(s.to_dict()) == (True, None)


def test_env_overrides():
    import os

    os.environ["VOLLEYBALL_LLM_MODEL"] = "claude-test"
    os.environ["VOLLEYBALL_FLAG_COT_ROUTING"] = "false"
    try:
        s = reload_settings()
        assert s.llm.model == "claude-test"
        assert s.flags.enable_chain_of_thought_routing is False
    finally:
        os.environ.pop("VOLLEYBALL_LLM_MODEL", None)
        os.environ.pop("VOLLEYBALL_FLAG_COT_ROUTING", None)
        reload_settings()


# --- registry & schemas ------------------------------------------------


def test_registry_has_all_tools():
    r = build_default_registry()
    names = set(r.names())
    expected = {
        "offensive_system",
        "serve_receive",
        "blocking",
        "defense",
        "analytics",
        "training",
        "opponent",
        "plan",
        "guardrail",
    }
    assert expected == names


def test_registry_manifest_matches_assets():
    import json

    r = build_default_registry()
    manifest = json.loads((ROOT / "assets" / "registry-manifest.json").read_text(encoding="utf-8"))
    assert {t["name"] for t in manifest} == set(r.names())


def test_tools_validate_well_formed():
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
        "plan": {"request": "build a game plan", "roster_profile": {}},
        "guardrail": {"tool_output": {}},
    }
    for name in r.names():
        tool = r.require(name)
        out = tool(samples[name], ctx)
        assert isinstance(out, dict), name
        if tool.category != "meta":
            assert "methodology" in out, name


def test_invalid_input_rejected():
    r = build_default_registry()
    tool = r.require("analytics")
    try:
        tool({"metrics": {"side_out_percentage": 200}}, _ctx())
        assert False, "should have raised ToolError"
    except ToolError:
        pass


# --- router --------------------------------------------------------------


def test_router_routes_offensive_system():
    r = build_default_registry()
    router = Router(r)
    decision = router.route("Design an offensive system 5-1 for two setters", _ctx())
    assert any(rt.tool == "offensive_system" for rt in decision.selected)
    assert decision.chain_of_thought


def test_router_flag_gates():
    import os

    os.environ["VOLLEYBALL_FLAG_OPPONENT"] = "false"
    try:
        reload_settings()
        r = build_default_registry()
        router = Router(r)
        decision = router.route("Analyze opponent tendencies", _ctx())
        assert not any(rt.tool == "opponent" for rt in decision.selected)
    finally:
        os.environ.pop("VOLLEYBALL_FLAG_OPPONENT", None)
        reload_settings()


# --- references ----------------------------------------------------------


def test_references_loaded():
    loader = ReferencesLoader()
    docs = loader.load_all()
    assert "offensive_system" in docs
    assert "defense_formations" in docs
    assert docs["offensive_system"].methodology or docs["offensive_system"].title


# --- end-to-end ----------------------------------------------------------


def test_advise_end_to_end():
    result = advise(
        "Design an offensive system for a two-setter roster with fast tempo",
        roster_profile={
            "setters_available": 2,
            "setter_quality": "high",
            "hitter_depth": "high",
            "attack_tempo": "fast",
        },
    )
    assert result["errors"] == []
    assert "offensive_system" in result["sections"]
    assert result["sections"]["offensive_system"]["methodology"]
    assert result["guardrails"]
    assert result["disclaimer"]


def test_advise_fallback_to_plan_on_generic():
    result = advise("Tell me something about volleyball", roster_profile={})
    assert result["request_id"]
    assert isinstance(result["sections"], dict)


# --- runner fallback (LLM-failure simulation) ---------------------------


def test_runner_survives_router_llm_failure():
    r = build_default_registry()

    def boom(_req, _names):
        raise RuntimeError("llm down")

    router = Router(r, llm=boom)
    decision = router.route("Design a blocking scheme", _ctx())
    assert decision.selected or decision.fallback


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
