"""Tests for the model-graded eval harness and the nested output contracts.

Run with:  python -m pytest tests/ -q   or   python tests/test_eval_and_contracts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.schema import validate, ValidationError
from tools.schemas import DECISION_SCORING_SCHEMA, GROUNDING_SCHEMA, OPTION_SCHEMA
from tools.registry import build_default_registry
from tools.base import ToolContext
from tools.llm_adapter import call_llm_json, LLMUnavailableError


def _ctx() -> ToolContext:
    return ToolContext()


# --- validator keyword completeness ------------------------------------


def test_additional_properties_false_rejects_extras():
    try:
        validate(
            {"a": 1, "b": 2},
            {
                "type": "object",
                "properties": {"a": {"type": "integer"}},
                "additionalProperties": False,
            },
        )
        assert False, "should reject extra keys"
    except ValidationError:
        pass


def test_additional_properties_schema_validates_extras():
    validate(
        {"a": 1, "b": 2},
        {
            "type": "object",
            "properties": {"a": {"type": "integer"}},
            "additionalProperties": {"type": "integer"},
        },
    )


def test_oneOf_exactly_one():
    validate(5, {"oneOf": [{"type": "string"}, {"type": "integer"}]})
    try:
        validate(5, {"oneOf": [{"type": "integer"}, {"type": "number"}]})
        assert False, "two matches should fail oneOf"
    except ValidationError:
        pass


def test_anyOf_at_least_one():
    validate(5, {"anyOf": [{"type": "string"}, {"type": "integer"}]})
    try:
        validate(5, {"anyOf": [{"type": "string"}, {"type": "boolean"}]})
        assert False, "no match should fail anyOf"
    except ValidationError:
        pass


def test_const_and_min_properties():
    try:
        validate(3, {"const": 4})
        assert False
    except ValidationError:
        pass
    try:
        validate({"a": 1}, {"type": "object", "minProperties": 2})
        assert False
    except ValidationError:
        pass


# --- nested output contracts -------------------------------------------

DECISION_SAMPLES = {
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
        "blocker_capability": {"block_height": "high", "timing": "high", "court_awareness": "high"},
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
}


def test_decision_tool_outputs_satisfy_nested_scoring_contract():
    r = build_default_registry()
    ctx = _ctx()
    for name, payload in DECISION_SAMPLES.items():
        out = r.require(name).run(payload, ctx)
        validate(out["scoring"], DECISION_SCORING_SCHEMA)
        for opt in out["scoring"]["options"]:
            validate(opt, OPTION_SCHEMA)
        assert out["scoring"]["best_band"] in {"high", "medium", "low", "very-low"}


def test_nested_validation_rejects_missing_option_score():
    bad = {
        "method": "weighted MCDA",
        "weights": {"x": 0.5},
        "options": [{"label": "5-1"}],
        "best_band": "high",
    }
    try:
        validate(bad, DECISION_SCORING_SCHEMA)
        assert False, "option missing score should be rejected"
    except ValidationError:
        pass


def test_nested_validation_rejects_bad_band():
    bad = {
        "method": "x",
        "weights": {"x": 0.5},
        "options": [{"label": "a", "score": 0.5}],
        "best_band": "excellent",
    }
    try:
        validate(bad, DECISION_SCORING_SCHEMA)
        assert False, "bad band should be rejected"
    except ValidationError:
        pass


def test_grounding_schema_accepts_full_grounding():
    from tools.rag import RagRetriever
    from references import ReferencesLoader

    rag = RagRetriever(ReferencesLoader())
    g = rag.ground_tool("offensive_system")
    validate(g.to_dict(), GROUNDING_SCHEMA)


def test_strict_output_validation_enforces_nested_contract():
    r = build_default_registry()
    ctx = _ctx()
    # Tamper: the __call__ path validates output when strict_schema_validation on.
    # A well-formed input must pass; this proves the nested schema is wired.
    out = r.require("blocking")(DECISION_SAMPLES["blocking"], ctx)
    assert "scoring" in out and out["scoring"]["options"][0]["score"] >= 0


# --- model-graded eval harness (heuristic fallback) --------------------


def test_eval_rubric_loads_and_has_six_dims():
    import json

    rubric = json.loads((ROOT / "assets" / "eval_rubric.json").read_text(encoding="utf-8"))
    ids = [d["id"] for d in rubric["dimensions"]]
    assert {
        "methodology_named",
        "scoring_shown",
        "guardrails_present",
        "grounding_verifiable",
        "recommendation_specific",
        "domain_appropriate",
    } == set(ids)
    assert rubric["pass_threshold"] > 0


def test_model_graded_eval_passes_in_heuristic_mode():
    import importlib

    evalmod = importlib.import_module("scripts.eval_model_graded")
    rubric = evalmod._load_rubric()
    scenario = {
        "id": "S3_blocking_fast_predictable",
        "request": "Recommend a blocking scheme against a fast-tempo opponent with a predictable setter",
        "profile": {
            "block_height": "high",
            "block_timing": "high",
            "court_awareness": "high",
            "opp_attack_tempo": "fast",
            "opp_setter_tendency": "predictable",
            "opp_attack_diversity": "low",
        },
    }
    graded = evalmod.grade_scenario(scenario, rubric, use_llm=False)
    assert graded["grader"].startswith("heuristic")
    assert graded["passed"] is True
    assert graded["overall"] >= rubric["pass_threshold"]
    # structural dims are deterministically 1.0 for this scenario
    dims = graded["dimensions"]
    assert dims["methodology_named"]["score"] == 1.0
    assert dims["scoring_shown"]["score"] == 1.0
    assert dims["guardrails_present"]["score"] == 1.0
    assert dims["grounding_verifiable"]["score"] == 1.0


def test_structural_scoring_shown_handles_analytics_normalised():
    import importlib

    evalmod = importlib.import_module("scripts.eval_model_graded")
    rubric = evalmod._load_rubric()
    scenario = {
        "id": "S4_analytics_tier",
        "request": "Evaluate our performance with side-out percentage, hitting efficiency and reception quality at elite level",
        "profile": {
            "metrics": {
                "side_out_percentage": 62,
                "hitting_efficiency": 0.36,
                "reception_quality": 68,
                "kill_percentage": 45,
                "ace_error_differential": 2,
            }
        },
    }
    graded = evalmod.grade_scenario(scenario, rubric, use_llm=False)
    assert graded["dimensions"]["scoring_shown"]["score"] == 1.0
    assert graded["passed"] is True


def test_call_llm_json_unavailable_without_key():
    # No OPENAI_API_KEY in CI -> graceful unavailable error (never a crash).
    import os

    saved = os.environ.pop("OPENAI_API_KEY", None)
    try:
        call_llm_json([{"role": "user", "content": "x"}])
        assert False, "should raise without an API key"
    except LLMUnavailableError:
        pass
    finally:
        if saved is not None:
            os.environ["OPENAI_API_KEY"] = saved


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
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(fns) - failures}/{len(fns)} passed")
    sys.exit(0 if failures == 0 else 1)
