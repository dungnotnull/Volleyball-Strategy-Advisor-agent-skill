"""Model-graded evaluation harness for the Volleyball Strategy Advisor.

Grades each tactical scenario's output against a rubric
(``assets/eval_rubric.json``) on six dimensions. When an LLM is configured
(``VOLLEYBALL_USE_LLM_EVAL=1`` + ``OPENAI_API_KEY``) the subjective dimensions
are graded by the model; otherwise the harness falls back to a deterministic
heuristic grader (structural dimensions are always graded deterministically, and
subjective dimensions receive a documented conservative baseline). The harness
never hard-fails when no LLM is available - this is the production-grade graceful
fallback.

Run:  python scripts/eval_model_graded.py [--report path.md]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hooks.logging_utils import configure_logging
from tools.runner import advise
from tools.llm_adapter import call_llm_json, LLMUnavailableError


# Shared with scripts/evaluate.py scenarios (kept in sync; intentionally
# duplicated so this harness is self-contained).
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
    },
    {
        "id": "S2_serve_receive_float",
        "request": "Design a serve-receive formation against a float-serving opponent with elite passers",
        "profile": {"passer_quality": "high", "opponent_serve": "float", "libero_receiving": True},
    },
    {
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
    },
]


def _load_rubric() -> dict:
    path = ROOT / "assets" / "eval_rubric.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _structural_score(dim_id: str, result: dict) -> float:
    sections = result.get("sections", {})
    if dim_id == "methodology_named":
        ok = any(isinstance(s, dict) and s.get("methodology") for s in sections.values())
        return 1.0 if ok else 0.0
    if dim_id == "scoring_shown":
        # The MCDA/normalisation model is shown: a scoring block with a method
        # and either ranked options (decision tools) or normalised values
        # (analytics) and weights.
        ok = any(
            isinstance(s, dict)
            and isinstance(s.get("scoring"), dict)
            and s["scoring"].get("method")
            and (s["scoring"].get("options") or s["scoring"].get("normalised"))
            and s["scoring"].get("weights")
            for s in sections.values()
        )
        return 1.0 if ok else 0.0
    if dim_id == "guardrails_present":
        return 1.0 if (result.get("guardrails") and result.get("disclaimer")) else 0.0
    if dim_id == "grounding_verifiable":
        ok = any(
            isinstance(s, dict)
            and isinstance(s.get("grounding"), dict)
            and s["grounding"].get("retrieved_principles")
            and s["grounding"].get("applied_checklist")
            for s in sections.values()
        )
        return 1.0 if ok else 0.0
    return 0.0


def _heuristic_grade(result: dict, rubric: dict) -> dict:
    dims = {}
    for d in rubric["dimensions"]:
        if d["kind"] == "structural":
            score = _structural_score(d["id"], result)
            dims[d["id"]] = {"score": score, "justification": "structural check"}
        else:
            # Conservative documented baseline when no LLM is available.
            dims[d["id"]] = {
                "score": 0.6,
                "justification": "heuristic baseline (LLM eval disabled)",
            }
    return dims


def _llm_grade(result: dict, rubric: dict, scenario: dict) -> dict:
    {d["id"]: d for d in rubric["dimensions"]}
    rubric_text = "\n".join(f"- {d['id']} (0..1): {d['description']}" for d in rubric["dimensions"])
    payload = json.dumps(result, ensure_ascii=False)[:6000]
    messages = [
        {
            "role": "system",
            "content": (
                "You are a volleyball tactics evaluation grader. Grade the skill "
                "output against the rubric. Return ONLY a JSON object: "
                '{"dimensions": {"<id>": {"score": <0..1>, '
                '"justification": "<short>"}}}. Rubric:\n' + rubric_text
            ),
        },
        {
            "role": "user",
            "content": (
                f"Scenario: {scenario['request']}\nRoster/profile: "
                f"{json.dumps(scenario['profile'])}\nSkill output (compact):\n{payload}"
            ),
        },
    ]
    raw = call_llm_json(messages, max_tokens=800, temperature=0.0)
    graded = raw.get("dimensions", {})
    dims = {}
    for d in rubric["dimensions"]:
        entry = graded.get(d["id"], {})
        score = float(entry.get("score", 0.0))
        score = max(0.0, min(1.0, score))
        # Structural dimensions are always recomputed deterministically so the
        # model cannot over-credit a missing structural element.
        if d["kind"] == "structural":
            score = _structural_score(d["id"], result)
            just = "structural check (LLM overridden)"
        else:
            just = str(entry.get("justification", "model-graded"))
        dims[d["id"]] = {"score": score, "justification": just}
    return dims


def _aggregate(dims: dict, rubric: dict) -> float:
    total = 0.0
    for d in rubric["dimensions"]:
        total += d["weight"] * dims[d["id"]]["score"]
    return round(total, 4)


def grade_scenario(scenario: dict, rubric: dict, use_llm: bool) -> dict:
    result = advise(scenario["request"], roster_profile=scenario["profile"])
    try:
        if not use_llm:
            raise LLMUnavailableError("LLM eval disabled by flag")
        dims = _llm_grade(result, rubric, scenario)
        grader = "llm"
    except (LLMUnavailableError, Exception) as exc:  # noqa: BLE001 - graceful fallback
        dims = _heuristic_grade(result, rubric)
        grader = f"heuristic ({type(exc).__name__})"
    score = _aggregate(dims, rubric)
    return {
        "id": scenario["id"],
        "grader": grader,
        "overall": score,
        "passed": score >= rubric["pass_threshold"],
        "sections": list(result.get("sections", {})),
        "dimensions": dims,
    }


def _write_report(report, all_pass, path):
    lines = [
        "# Model-Graded Evaluation Report - Volleyball Strategy Advisor",
        "",
        f"Overall: {'ALL PASSED' if all_pass else 'FAILURES PRESENT'} "
        f"(threshold {report[0]['threshold']})",
        "",
        "| Scenario | Grader | Overall | Passed |",
        "|---|---|---|---|",
    ]
    for r in report:
        mark = "PASS" if r["passed"] else "FAIL"
        lines.append(f"| {r['id']} | {r['grader']} | {r['overall']} | {mark} |")
    lines += ["", "## Per-dimension scores"]
    for r in report:
        lines.append(f"### {r['id']} (grader: {r['grader']}, overall: {r['overall']})")
        for did, d in r["dimensions"].items():
            lines.append(f"- {did}: {d['score']} - {d['justification']}")
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote evaluation report to {path}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Volleyball Strategy Advisor model-graded evaluation"
    )
    parser.add_argument("--report", "-r", help="Write a markdown report to this path")
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Grade subjective dims with an LLM (needs VOLLEYBALL_USE_LLM_EVAL=1 + OPENAI_API_KEY)",
    )
    args = parser.parse_args()

    configure_logging()
    rubric = _load_rubric()
    env_use_llm = args.use_llm or os.environ.get("VOLLEYBALL_USE_LLM_EVAL", "").lower() in {
        "1",
        "true",
        "yes",
    }

    report = []
    all_pass = True
    for sc in SCENARIOS:
        graded = grade_scenario(sc, rubric, env_use_llm)
        report.append(graded)
        if not graded["passed"]:
            all_pass = False
    report[0]["threshold"] = rubric["pass_threshold"]  # for the report header
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(
        f"\n[eval_model_graded] "
        f"{'ALL PASSED' if all_pass else 'FAILURES PRESENT'} "
        f"(threshold {rubric['pass_threshold']})"
    )
    if args.report:
        _write_report(report, all_pass, args.report)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
