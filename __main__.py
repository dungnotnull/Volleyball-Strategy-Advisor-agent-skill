"""Convenience entry point: ``python __main__.py "<request>" [--profile ...]``.

Delegates to ``scripts.run.main`` so the skill is runnable without referencing
the scripts path explicitly.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from scripts.run import main

if __name__ == "__main__":
    raise SystemExit(main())
