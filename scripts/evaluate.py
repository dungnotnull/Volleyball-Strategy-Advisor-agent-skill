"""Evaluation runner - the skill-creator "test prompts" phase (Phase 5).

Runs the runtime against 5 varied tactical scenarios and scores each output
on structural and methodology-naming heuristics a subject-matter-competent
reviewer would check (per PROJECT-detail.md 6 success criteria). Prints a
report; exit code 0 = all scenarios passed.

Run:  python scripts/evaluate.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hooks.logging_utils import configure_logging
from tools.runner import advise


SCENARIOS = [
    {
        "id": "S1_offensive_system_two_setter",
        "request": "Design an offensive system for a two-setter roster with high setter quality and deep hitters, fast tempo",
        "profile": {
            "setters_available": 2,
            "setter_quality": "high",
            "hitter_depth": "high",
            "attack_tempo": "fast",
            "team_level": "elite",
        },
        "expect_tools": ["offensive_system"],
    },
    {
        "id": "S2_serve_receive_float",
        "request": "Design a serve-receive formation against a float-serving opponent with elite passers",
        "profile": {"passer_quality": "high", "opponent_serve": "float", "libero_receiving": True},
        "expect_tools": ["serve_receive"],
    },
    {
        "id": "S3_blocking_fast_predictable",
        "request": "Recommend a blocking scheme against a fast-tempo opponent with a predictable setter",
        "profile": {
            "block_height": "high",
            "block_timing": "high",
            "court_awareness": "high",
            "opp_attack_tempo": "fast",
            "opp_attack_diversity": "low",
            "opp_setter_tendency": "predictable",
        },
        "expect_tools": ["blocking"],
    },
    {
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
        "expect_tools": ["analytics"],
    },
    {
        "id": "S5_full_gameplan",
        "request": "Build a complete game plan: offense, serve receive, blocking, defense and opponent analysis",
        "profile": {
            "setters_available": 2,
            "setter_quality": "high",
            "hitter_depth": "high",
            "attack_tempo": "fast",
            "passer_quality": "high",
            "opponent_serve": "float",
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
            "opponent_tendencies": {
                "setter_tendency": "predictable",
                "attack_distribution": "outside_heavy",
                "serve_type": "jump_topspin",
                "block_readiness": "low",
                "tip_frequency": "high",
            },
        },
        "expect_tools": ["offensive_system", "serve_receive", "blocking", "defense"],
    },
]


def _score(result: dict, scenario: dict) -> dict:
    checks = {}
    errors = result.get("errors", [])
    checks["no_runtime_errors"] = len(errors) == 0
    sections = result.get("sections", {})
    selected_tools = {r["tool"] for r in result["routing"]["selected"]}
    expected = set(scenario["expect_tools"])
    checks["expected_tool_routed"] = expected.issubset(selected_tools | set(sections))
    has_methodology = any(
        isinstance(s, dict) and ("methodology" in s or "citations" in s) for s in sections.values()
    )
    checks["methodology_named"] = has_methodology
    checks["guardrails_present"] = bool(result.get("guardrails"))
    checks["cot_visible"] = bool(result.get("chain_of_thought"))
    has_grounding = any(isinstance(s, dict) and "grounding" in s for s in sections.values())
    checks["rag_grounded"] = has_grounding
    passed = all(checks.values())
    return {"checks": checks, "passed": passed}


def _write_report(report, all_pass, path):
    import io as _io

    lines = [
        "# Evaluation Report - Volleyball Strategy Advisor",
        "",
        f"Overall: {'ALL PASSED' if all_pass else 'FAILURES PRESENT'}",
        "",
        "| Scenario | Tools | Passed |",
        "|---|---|---|",
    ]
    for r in report:
        mark = "PASS" if r["passed"] else "FAIL"
        lines.append(f"| {r['id']} | {', '.join(r['selected'])} | {mark} |")
    lines += ["", "## Per-scenario checks"]
    for r in report:
        lines += [
            f"### {r['id']}",
            f"- selected tools: {', '.join(r['selected'])}",
            f"- sections: {', '.join(r['sections'])}",
            f"- passed: {r['passed']}",
            "- checks:",
        ]
        for k, v in r["checks"].items():
            lines.append(f"  - {k}: {v}")
        lines.append("")
    with _io.open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"wrote evaluation report to {path}", file=sys.stderr)


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Volleyball Strategy Advisor evaluation runner")
    parser.add_argument("--report", "-r", help="Write a markdown evaluation report to this path")
    args = parser.parse_args()

    configure_logging()
    report = []
    all_pass = True
    for sc in SCENARIOS:
        result = advise(sc["request"], roster_profile=sc["profile"])
        score = _score(result, sc)
        report.append(
            {
                "id": sc["id"],
                "selected": [r["tool"] for r in result["routing"]["selected"]],
                "sections": list(result["sections"]),
                **score,
            }
        )
        if not score["passed"]:
            all_pass = False
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\n[evaluate] {'ALL PASSED' if all_pass else 'FAILURES PRESENT'}")
    if args.report:
        _write_report(report, all_pass, args.report)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
