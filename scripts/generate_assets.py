"""Generate static asset files (registry manifest + per-tool JSON schemas) from
the live tool registry so the contract is single-sourced.

Run:  python scripts/generate_assets.py
Outputs into assets/ (schemas/*.json, registry-manifest.json, tool-index.json).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.registry import build_default_registry


def main() -> int:
    registry = build_default_registry()
    assets_dir = ROOT / "assets"
    schemas_dir = assets_dir / "schemas"
    schemas_dir.mkdir(parents=True, exist_ok=True)

    manifest = registry.manifest()

    (assets_dir / "registry-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    tool_index = [
        {
            "name": t["name"],
            "description": t["description"],
            "category": t["category"],
            "requires_flags": t["requires_flags"],
        }
        for t in manifest
    ]
    (assets_dir / "tool-index.json").write_text(
        json.dumps(tool_index, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    for tool in manifest:
        out = {
            "name": tool["name"],
            "description": tool["description"],
            "category": tool["category"],
            "requires_flags": tool["requires_flags"],
            "input_schema": tool["input_schema"],
            "output_schema": tool["output_schema"],
        }
        (schemas_dir / f"{tool['name']}.json").write_text(
            json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    print(f"Generated manifest + {len(manifest)} schema files in {assets_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
