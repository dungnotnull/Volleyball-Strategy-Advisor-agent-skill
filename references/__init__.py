"""References loader for the Volleyball Strategy Advisor.

Loads markdown reference files under ``references/`` and exposes them as
structured objects to tools and hooks. Each reference doc is parsed for:
  - a ``methodology`` line (``> Methodology: ...``),
  - operational-principle bullets (``- ...``) surfaced as RAG grounding,
  - a numbered ``## Checklist`` / numbered items,
  - a ``## Citations`` bullet list of source references.

Falls back gracefully when files are absent (minimal deployments), so the
skill never hard-fails to ground its reasoning.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import get_settings

_logger = logging.getLogger("volleyball.references")


@dataclass
class ReferenceDocument:
    name: str
    title: str
    methodology: str
    body: str
    citation_keys: List[str] = field(default_factory=list)

    def excerpt(self, max_chars: int = 600) -> str:
        if len(self.body) <= max_chars:
            return self.body
        return self.body[:max_chars].rsplit(" ", 1)[0] + "..."

    def principles(self) -> list[str]:
        """Extract operational-principle bullets from the reference body.

        Collects every '- ' bullet (with its continuation lines) found anywhere
        in the document; these are the distilled operational findings the RAG
        retriever surfaces as grounding evidence.
        """
        return _extract_bullets(self.body)

    def checklist(self) -> list[str]:
        """Extract numbered checklist items (e.g. '1. ...')."""
        return _extract_numbered(self.body)

    def citation_lines(self) -> list[str]:
        """Extract plain citation lines from the '## Citations' section."""
        lines: list[str] = []
        in_citations = False
        for raw in self.body.splitlines():
            stripped = raw.strip()
            if stripped.startswith("## "):
                in_citations = stripped.lower().startswith("## citations")
                continue
            if in_citations and stripped.startswith("- "):
                lines.append(stripped[2:].strip())
        return lines


def _extract_bullets(text: str) -> list[str]:
    """Return contiguous '- ' bullets with continuation lines folded in."""
    out: list[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        stripped = lines[i].lstrip()
        if stripped.startswith("- "):
            chunk = [stripped[2:].strip()]
            j = i + 1
            while j < len(lines):
                nxt = lines[j].strip()
                if (not nxt) or nxt.startswith("- ") or nxt.startswith("#") or \
                        (nxt[:1].isdigit() and ". " in nxt[:3]):
                    break
                chunk.append(nxt)
                j += 1
            out.append(" ".join(chunk))
            i = j
        else:
            i += 1
    return out


def _extract_numbered(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.splitlines():
        s = raw.strip()
        if len(s) >= 3 and s[0].isdigit() and s[1:].lstrip().startswith(". "):
            out.append(s.split(". ", 1)[1].strip())
    return out


class ReferencesLoader:
    """Loads and caches reference documents keyed by file stem."""

    def __init__(self, directory: Optional[Path] = None) -> None:
        settings = get_settings()
        self.directory = directory or settings.paths.references_dir
        self._cache: Dict[str, ReferenceDocument] = {}
        self._loaded = False

    def load_all(self) -> Dict[str, ReferenceDocument]:
        if self._loaded:
            return self._cache
        if not self.directory.exists():
            _logger.warning("references dir not found: %s", self.directory)
            self._loaded = True
            return self._cache
        for path in sorted(self.directory.glob("*.md")):
            doc = self._parse_file(path)
            if doc is not None:
                self._cache[doc.name] = doc
        self._loaded = True
        return self._cache

    def _parse_file(self, path: Path) -> Optional[ReferenceDocument]:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            _logger.warning("could not read %s: %s", path, exc)
            return None
        lines = text.splitlines()
        title = path.stem.replace("_", " ").title()
        methodology = ""
        for line in lines:
            stripped = line.strip().lstrip(">").strip()
            if stripped.lower().startswith("methodology:"):
                methodology = stripped.split(":", 1)[1].strip()
                break
        return ReferenceDocument(
            name=path.stem,
            title=title,
            methodology=methodology,
            body=text,
        )

    def get(self, name: str) -> Optional[ReferenceDocument]:
        self.load_all()
        return self._cache.get(name)

    def search(self, query: str) -> List[ReferenceDocument]:
        self.load_all()
        q = query.lower()
        scored: List[tuple[int, ReferenceDocument]] = []
        for doc in self._cache.values():
            text = (doc.title + " " + doc.body).lower()
            score = sum(1 for term in q.split() if term in text)
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored]

    def to_index(self) -> List[Dict[str, Any]]:
        self.load_all()
        return [
            {"name": d.name, "title": d.title, "methodology": d.methodology}
            for d in self._cache.values()
        ]


def get_references_loader() -> ReferencesLoader:
    return ReferencesLoader()