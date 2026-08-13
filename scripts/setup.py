"""Local setup & seeding script.

Validates the environment, regenerates static assets from the live registry,
seeds the references index, and runs a smoke test of the runtime. Safe to run
idempotently. Intended for first-time local setup and CI verification.

Run:  python scripts/setup.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _step(label: str, fn) -> None:
    print(f"[setup] {label}...", flush=True)
    fn()


def check_python() -> None:
    print(f"  python = {sys.version.split()[0]}")


def check_imports() -> None:
    failures = []
    for mod in [
        "config.settings",
        "config.schema",
        "references",
        "hooks.events",
        "hooks.lifecycle",
        "hooks.logging_utils",
        "tools.registry",
        "tools.router",
        "tools.runner",
        "tools.tactics.offensive_system",
        "tools.tactics.serve_receive",
        "tools.tactics.blocking",
        "tools.tactics.defense",
        "tools.tactics.analytics",
        "tools.tactics.training",
        "tools.tactics.opponent",
        "tools.meta.plan",
        "tools.meta.guardrail",
    ]:
        try:
            __import__(mod)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{mod}: {exc}")
    if failures:
        print("  IMPORT FAILURES:")
        for f in failures:
            print(f"   - {f}")
        sys.exit(1)
    print("  all core modules import cleanly")


def check_config() -> None:
    from config.settings import get_settings
    from config.schema import SkillConfigSchema

    s = get_settings()
    ok, err = SkillConfigSchema.validate(s.to_dict())
    if not ok:
        print(f"  config validation FAILED: {err}")
        sys.exit(1)
    print(f"  config valid: {s.environment} / {s.llm.model}")


def regenerate_assets() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "generate_assets.py")],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"  asset generation FAILED: {result.stderr.strip()}")
        sys.exit(1)
    print("  " + result.stdout.strip())


def check_references() -> None:
    from references import ReferencesLoader

    loader = ReferencesLoader()
    docs = loader.load_all()
    names = sorted(docs)
    print(f"  loaded {len(names)} reference docs: {', '.join(names)}")
    if len(names) < 7:
        print("  WARNING: expected at least 7 reference documents")


def smoke_test() -> None:
    from tools.runner import advise

    result = advise(
        "Design an offensive system for a two-setter roster with fast tempo",
        roster_profile={
            "setters_available": 2,
            "setter_quality": "high",
            "hitter_depth": "high",
            "attack_tempo": "fast",
        },
    )
    if result.get("errors"):
        print(f"  smoke test FAILED: {result['errors']}")
        sys.exit(1)
    sections = list(result.get("sections", {}))
    print(f"  smoke test OK; sections: {sections}")


def main() -> int:
    _step("check python", check_python)
    _step("check imports", check_imports)
    _step("validate config", check_config)
    _step("regenerate assets", regenerate_assets)
    _step("load references", check_references)
    _step("runtime smoke test", smoke_test)
    print("[setup] complete - skill ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
