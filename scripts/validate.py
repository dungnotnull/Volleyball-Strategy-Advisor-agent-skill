"""Validation script - runs structural + contract validation for the skill.

Checks:
  1. Config validates against its JSON-schema-like contract.
  2. Every tool in the registry validates against its declared input/output
     schema (using a representative well-formed payload).
  3. Citation integrity: every emitted citation resolves to the registry.
  4. Asset manifest is in sync with the live registry.
  5. All reference docs are present.

Exit code 0 = all green; non-zero = failures reported.
Run:  python scripts/validate.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import get_settings
from config.schema import SkillConfigSchema, ValidationError
from tools.registry import build_default_registry
from tools.base import ToolContext
from tools.citations import unknown_citations
from references import ReferencesLoader
from tools.rag import RagRetriever


def _fail(msg: str) -> None:
    print(f"  FAIL: {msg}")
    _fail.count += 1  # type: ignore[attr-defined]


_fail.count = 0  # type: ignore[attr-defined]


WELL_FORMED = {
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
    "analytics": {
        "metrics": {"side_out_percentage": 60, "hitting_efficiency": 0.32, "reception_quality": 65}
    },
    "training": {
        "tactical_objective": "offensive_system_execution",
        "week_in_cycle": 2,
        "days_per_week": 4,
        "match_day_offset": 7,
    },
    "opponent": {
        "opponent_tendencies": {
            "setter_tendency": "predictable",
            "attack_distribution": "outside_heavy",
        }
    },
    "plan": {"request": "design a game plan", "roster_profile": {}},
    "guardrail": {"tool_output": {}},
}


def check_config() -> None:
    print("[validate] config")
    s = get_settings()
    ok, err = SkillConfigSchema.validate(s.to_dict())
    print("  ok" if ok else _fail(f"config invalid: {err}"))


def check_tools() -> None:
    print("[validate] tools")
    registry = build_default_registry()
    ctx = ToolContext()
    for name in registry.names():
        tool = registry.get(name)
        payload = WELL_FORMED.get(name)
        if payload is None:
            _fail(f"{name}: no representative payload defined")
            continue
        try:
            tool.validate_input(payload)
            result = tool.run(payload, ctx)
            if ctx.settings.flags.strict_schema_validation:
                tool.validate_output(result)
            print(f"  ok: {name}")
        except ValidationError as exc:
            _fail(f"{name} schema: {exc}")
        except Exception as exc:  # noqa: BLE001
            _fail(f"{name} run: {exc}")


def check_citation_integrity() -> None:
    print("[validate] citation integrity")
    registry = build_default_registry()
    ctx = ToolContext()
    total_unknown = 0
    for name in registry.names():
        tool = registry.get(name)
        payload = WELL_FORMED.get(name)
        if payload is None:
            continue
        try:
            result = tool.run(payload, ctx)
        except Exception:
            continue
        cites = result.get("citations", []) if isinstance(result, dict) else []
        unk = unknown_citations(cites)
        if unk:
            total_unknown += len(unk)
            _fail(f"{name} emits unknown citations: {unk}")
    if total_unknown == 0:
        print("  ok (no fabricated citations)")


def check_assets_sync() -> None:
    print("[validate] assets sync")
    registry = build_default_registry()
    manifest_path = ROOT / "assets" / "registry-manifest.json"
    if not manifest_path.exists():
        _fail("registry-manifest.json missing - run scripts/generate_assets.py")
        return
    on_disk = json.loads(manifest_path.read_text(encoding="utf-8"))
    live = registry.manifest()
    on_disk_names = {t["name"] for t in on_disk}
    live_names = {t["name"] for t in live}
    if on_disk_names != live_names:
        _fail(f"manifest out of sync. disk={sorted(on_disk_names)} live={sorted(live_names)}")
        return
    print(f"  ok ({len(live_names)} tools)")


def check_references() -> None:
    print("[validate] references")
    loader = ReferencesLoader()
    docs = loader.load_all()
    expected = {
        "offensive_system",
        "serve_receive",
        "blocking",
        "defense_formations",
        "analytics_metrics",
        "periodization",
        "opponent_analysis",
        "prompt_templates",
    }
    missing = expected - set(docs)
    if missing:
        _fail(f"missing reference docs: {sorted(missing)}")
    else:
        print(f"  ok ({len(docs)} docs)")


def check_grounding_citations() -> None:
    """Citation integrity for RAG grounding: every source_citation a reference
    doc exposes must resolve to the canonical registry (no fabricated grounding
    sources)."""
    print("[validate] grounding citation integrity")
    loader = ReferencesLoader()
    rag = RagRetriever(loader)
    total_unknown = 0
    for tool in [
        "offensive_system",
        "serve_receive",
        "blocking",
        "defense",
        "analytics",
        "training",
        "opponent",
    ]:
        g = rag.ground_tool(tool)
        if g is None:
            _fail(f"{tool}: no grounding produced")
            continue
        unk = unknown_citations(g.source_citations)
        if unk:
            total_unknown += len(unk)
            _fail(f"{tool}: grounding emits unknown citations: {unk}")
    if total_unknown == 0:
        print("  ok (grounding citations resolve to registry)")


def main() -> int:
    check_config()
    check_tools()
    check_citation_integrity()
    check_grounding_citations()
    check_assets_sync()
    check_references()
    if _fail.count == 0:  # type: ignore[attr-defined]
        print("[validate] ALL GREEN")
        return 0
    print(f"[validate] {_fail.count} FAILURES")  # type: ignore[attr-defined]
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
