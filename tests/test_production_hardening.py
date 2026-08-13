"""Production-hardening tests: feature-flag honoring, context-window/token
management, and file-based observability for the Volleyball Strategy Advisor.

Run with:  python -m pytest tests/ -q   or   python tests/test_production_hardening.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import reload_settings
from tools.registry import build_default_registry
from tools.router import Router
from tools.runner import advise
from tools.base import ToolContext
from tools.token_budget import estimate_tokens, OutputMode, compact_result


PROFILE = {
    "setters_available": 2,
    "setter_quality": "high",
    "hitter_depth": "high",
    "attack_tempo": "fast",
}


def _ctx() -> ToolContext:
    return ToolContext()


# --- feature flag honoring ----------------------------------------------


def test_cot_flag_off_blanks_trace():
    os.environ["VOLLEYBALL_FLAG_COT_ROUTING"] = "false"
    try:
        reload_settings()
        r = build_default_registry()
        router = Router(r)
        decision = router.route("Design an offensive system with fast tempo", _ctx())
        assert decision.chain_of_thought == []
        # routing still selects a tool (behaviour unchanged, only the trace hidden)
        assert decision.selected
    finally:
        os.environ.pop("VOLLEYBALL_FLAG_COT_ROUTING", None)
        reload_settings()


def test_include_citations_flag_off_strips():
    os.environ["VOLLEYBALL_FLAG_CITATIONS"] = "false"
    try:
        reload_settings()
        result = advise(
            "Design an offensive system for a two-setter roster", roster_profile=PROFILE
        )
        sec = result["sections"]["offensive_system"]
        assert "citations" not in sec, "citations should be stripped when flag off"
        # methodology + recommendation still present
        assert sec["methodology"]
        assert sec["recommended_system"]
    finally:
        os.environ.pop("VOLLEYBALL_FLAG_CITATIONS", None)
        reload_settings()


def test_flags_on_by_default_emit_citations_and_trace():
    result = advise("Design an offensive system for a two-setter roster", roster_profile=PROFILE)
    sec = result["sections"]["offensive_system"]
    assert sec.get("citations")
    assert result["chain_of_thought"]


# --- context-window / token management ----------------------------------


def test_token_estimate_positive_and_monotonic():
    small = estimate_tokens({"a": 1})
    big = estimate_tokens({"a": "x" * 1000})
    assert small > 0 and big > small


def test_output_mode_full_preserves_everything():
    result = advise(
        "Design an offensive system for a two-setter roster",
        roster_profile=PROFILE,
        output_mode="full",
    )
    assert result["output_mode"] == "full"
    sec = result["sections"]["offensive_system"]
    assert len(sec["scoring"]["options"]) >= 2
    assert len(sec["citations"]) >= 4
    assert len(sec["grounding"]["retrieved_principles"]) == 3
    assert result["estimated_tokens"] > 0


def test_output_mode_compact_trims():
    result = advise(
        "Design an offensive system for a two-setter roster",
        roster_profile=PROFILE,
        output_mode="compact",
    )
    assert result["output_mode"] == "compact"
    sec = result["sections"]["offensive_system"]
    assert len(sec["scoring"]["options"]) <= 3
    assert len(sec["citations"]) <= 3
    assert len(sec["grounding"]["retrieved_principles"]) <= 1
    # recommendation unchanged by compaction
    assert sec["recommended_system"]
    assert result["estimated_tokens"] > 0


def test_output_mode_executive_minimal():
    result = advise(
        "Design an offensive system for a two-setter roster",
        roster_profile=PROFILE,
        output_mode="executive",
    )
    assert result["output_mode"] == "executive"
    sec = result["sections"]["offensive_system"]
    assert "scoring" not in sec
    assert sec["best_band"]
    assert sec["recommended_system"]
    assert result["chain_of_thought"] == []


def test_token_budget_downgrades_mode():
    full = advise(
        "Build a complete game plan: offense, blocking, defense",
        roster_profile={
            **PROFILE,
            "block_height": "high",
            "block_timing": "high",
            "court_awareness": "high",
            "opp_attack_tempo": "fast",
            "opp_setter_tendency": "predictable",
            "opp_attack_diversity": "low",
            "dig_skill": "high",
            "court_coverage": "high",
            "opp_attack_zones": "outside_heavy",
            "opp_tip_frequency": "low",
        },
        output_mode="full",
    )
    # Force a tight budget that full cannot meet -> must downgrade.
    budget = advise(
        "Build a complete game plan: offense, blocking, defense",
        roster_profile={
            **PROFILE,
            "block_height": "high",
            "block_timing": "high",
            "court_awareness": "high",
            "opp_attack_tempo": "fast",
            "opp_setter_tendency": "predictable",
            "opp_attack_diversity": "low",
            "dig_skill": "high",
            "court_coverage": "high",
            "opp_attack_zones": "outside_heavy",
            "opp_tip_frequency": "low",
        },
        output_mode="full",
        token_budget=200,
    )
    assert budget["estimated_tokens"] <= full["estimated_tokens"]
    assert budget["output_mode"] in {"compact", "executive"}


def test_token_budget_floor_reports_exceeded():
    res = compact_result(
        {
            "sections": {
                "t": {
                    "recommended_system": "6-2",
                    "scoring": {
                        "options": [{"label": "5-1", "score": 0.6}] * 20,
                        "best_band": "high",
                    },
                    "methodology": "m",
                    "rationale": "r" * 500,
                    "citations": ["c"] * 20,
                    "grounding": {
                        "retrieved_principles": [{"principle": "p"}] * 10,
                        "applied_checklist": ["a"] * 10,
                    },
                    "guardrails": ["g"] * 10,
                    "disclaimer": "d",
                }
            },
            "guardrails": ["g"] * 10,
            "chain_of_thought": ["c"] * 10,
            "routing": {},
            "grounding": {},
            "disclaimer": "d",
        },
        mode=OutputMode.FULL,
        token_budget=1,
    )
    assert res["output_mode"] == "executive"
    assert res.get("budget_exceeded") is True


def test_compact_preserves_recommendation():
    result = advise("Design an offensive system for a two-setter roster", roster_profile=PROFILE)
    full_rec = result["sections"]["offensive_system"]["recommended_system"]
    compact = advise(
        "Design an offensive system for a two-setter roster",
        roster_profile=PROFILE,
        output_mode="compact",
    )
    assert compact["sections"]["offensive_system"]["recommended_system"] == full_rec


def test_invalid_output_mode_falls_back_to_full():
    result = advise(
        "Design an offensive system for a two-setter roster",
        roster_profile=PROFILE,
        output_mode="nonsense",
    )
    assert result["output_mode"] == "full"


# --- observability: file logging ----------------------------------------


def test_file_logging_writes_jsonl(tmp_path=None):
    log_file = ROOT / ".logs" / "test_run.jsonl"
    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        if log_file.exists():
            log_file.unlink()
        os.environ["VOLLEYBALL_LOG_FILE"] = str(log_file)
        try:
            reload_settings()
            # Force reconfiguration by resetting the module flag.
            from hooks import logging_utils

            logging_utils._CONFIGURED = False
            advise("Design an offensive system for a two-setter roster", roster_profile=PROFILE)
        finally:
            os.environ.pop("VOLLEYBALL_LOG_FILE", None)
            reload_settings()
            from hooks import logging_utils

            logging_utils._CONFIGURED = False
            logging_utils.configure_logging()  # reconfigure to stderr-only, release file
        assert log_file.exists(), "log file was not created"
        lines = [ln for ln in log_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert lines, "log file is empty"
        # Every non-empty line must be valid JSON (structured logging).
        for ln in lines:
            obj = json.loads(ln)
            assert "ts" in obj and "level" in obj and "message" in obj
    finally:
        if log_file.exists():
            log_file.unlink()
        # best-effort cleanup of the test log dir if empty
        try:
            if log_file.parent.exists() and not any(log_file.parent.iterdir()):
                log_file.parent.rmdir()
        except OSError:
            pass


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
