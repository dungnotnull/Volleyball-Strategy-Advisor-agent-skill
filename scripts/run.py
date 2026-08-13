"""Command-line runner for the Volleyball Strategy Advisor skill.

Usage:
    python scripts/run.py "Design an offensive system for a two-setter roster"
    python scripts/run.py --request "..." --profile scripts/examples/sample_profile.json
    python scripts/run.py --request "..." --tools offensive_system blocking

Emits a structured JSON result to stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hooks.logging_utils import configure_logging
from tools.runner import advise


def _load_profile(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Volleyball Strategy Advisor CLI")
    parser.add_argument("request", nargs="?", help="Natural-language tactical request")
    parser.add_argument("--request", dest="request_opt", help="Request (alternative form)")
    parser.add_argument("--profile", help="Path to a JSON roster/profile file")
    parser.add_argument("--tools", nargs="*", help="Explicit tool names to run")
    parser.add_argument("--output", "-o", help="Write JSON result to this file (utf-8, no BOM)")
    parser.add_argument("--pretty", action="store_true", default=True)
    args = parser.parse_args()

    request = args.request or args.request_opt
    if not request:
        parser.error("a request is required")

    profile = _load_profile(args.profile) if args.profile else None

    configure_logging()
    result = advise(request, roster_profile=profile, explicit_tools=args.tools)
    rendered = json.dumps(result, indent=2 if args.pretty else None, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
        print(f"wrote result to {args.output}", file=sys.stderr)
    else:
        print(rendered)
    return 0 if not result.get("errors") else 1


if __name__ == "__main__":
    raise SystemExit(main())
