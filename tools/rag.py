"""RAG (retrieval-augmented grounding) for the Volleyball Strategy Advisor.

Deterministic, dependency-free retrieval that grounds each tool's output in the
verbatim operational principles extracted from ``references/*.md``. There is no
LLM in the loop here - "RAG-grounded generation" means the runtime *retrieves*
the top-k relevant reference snippets and *surfaces* them as evidence alongside
each recommendation, so rationale is verifiable against the knowledge base
rather than asserted.

The retriever:
  1. maps each tool to its primary reference doc + a retrieval query,
  2. scores the doc's extracted principles by query term overlap,
  3. returns the top-k principles (verbatim), the applied checklist, the
     methodology, supporting references, and the source citation lines.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from references import ReferencesLoader, ReferenceDocument

_logger = logging.getLogger("volleyball.rag")


# tool name -> primary reference doc + retrieval query
TOOL_GROUNDING_MAP: Dict[str, Dict[str, str]] = {
    "offensive_system": {
        "reference": "offensive_system",
        "query": "offensive system 5-1 6-2 4-2 setter rotation hitter tempo attack diversity substitution",
    },
    "serve_receive": {
        "reference": "serve_receive",
        "query": "serve receive formation W U overlap passing coverage transition libero reception quality",
    },
    "blocking": {
        "reference": "blocking",
        "query": "read blocking commit blocking blocker timing court awareness setter tendency attack tempo",
    },
    "defense": {
        "reference": "defense_formations",
        "query": "back-row defense perimeter rotation man-up formation digging tip coverage seam transition",
    },
    "analytics": {
        "reference": "analytics_metrics",
        "query": "side out percentage hitting efficiency reception quality analytics normalisation kill performance indicator",
    },
    "training": {
        "reference": "periodization",
        "query": "periodization training session load intensity accumulation intensification recovery taper volleyball",
    },
    "opponent": {
        "reference": "opponent_analysis",
        "query": "opponent tendency setter attack distribution serve type block readiness exploitable adjustment",
    },
}


_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "that",
    "this",
    "are",
    "via",
    "per",
    "off",
    "vs",
}


def _tokenise(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 2]


def _term_overlap(text: str, query_tokens: List[str]) -> float:
    if not query_tokens:
        return 0.0
    text_tokens = set(_tokenise(text))
    hits = sum(1 for t in query_tokens if t in text_tokens)
    return hits / len(query_tokens)


@dataclass
class GroundingResult:
    primary_reference: str
    methodology: str
    retrieved_principles: List[Dict[str, Any]] = field(default_factory=list)
    applied_checklist: List[str] = field(default_factory=list)
    supporting_references: List[Dict[str, Any]] = field(default_factory=list)
    source_citations: List[str] = field(default_factory=list)
    grounding_note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primary_reference": self.primary_reference,
            "methodology": self.methodology,
            "retrieved_principles": self.retrieved_principles,
            "applied_checklist": self.applied_checklist,
            "supporting_references": self.supporting_references,
            "source_citations": self.source_citations,
            "grounding_note": self.grounding_note,
        }


class RagRetriever:
    """Retrieves & grounds tool outputs in the references knowledge base."""

    def __init__(
        self, loader: ReferencesLoader, k_principles: int = 3, k_supporting: int = 2
    ) -> None:
        self.loader = loader
        self.k_principles = k_principles
        self.k_supporting = k_supporting

    def retrieve_docs(self, query: str, k: int = 5) -> List[ReferenceDocument]:
        return self.loader.search(query)[:k]

    def ground_tool(self, tool_name: str) -> Optional[GroundingResult]:
        meta = TOOL_GROUNDING_MAP.get(tool_name)
        if meta is None:
            return None
        doc = self.loader.get(meta["reference"])
        if doc is None:
            _logger.warning("RAG: no reference doc for tool %s", tool_name)
            return None

        query_tokens = _tokenise(meta["query"])
        principles = doc.principles()
        scored = sorted(
            ((_term_overlap(p, query_tokens), idx, p) for idx, p in enumerate(principles)),
            key=lambda x: (x[0], -x[1]),
            reverse=True,
        )
        chosen: List[Dict[str, Any]] = []
        scored_only = [(s, p) for s, _, p in scored if s > 0]
        source = scored_only if scored_only else [(0.0, p) for _, _, p in scored]
        for score, principle in source[: self.k_principles]:
            chosen.append({"principle": principle, "relevance": round(score, 3)})

        supporting: List[Dict[str, Any]] = []
        for d in self.retrieve_docs(meta["query"], k=6):
            if d.name == doc.name:
                continue
            score = _term_overlap(d.methodology + " " + d.title, query_tokens)
            if score <= 0 and len(supporting) == 0:
                score = 0.0
            supporting.append(
                {
                    "reference": d.name,
                    "methodology": d.methodology,
                    "relevance": round(score, 3),
                }
            )
            if len(supporting) >= self.k_supporting:
                break

        return GroundingResult(
            primary_reference=doc.name,
            methodology=doc.methodology or doc.title,
            retrieved_principles=chosen,
            applied_checklist=doc.checklist(),
            supporting_references=supporting,
            source_citations=doc.citation_lines(),
            grounding_note=(
                f"Recommendation grounded in references/{doc.name}.md "
                f"(methodology: {doc.methodology or doc.title}). Top principles "
                f"retrieved by query term overlap and surfaced verbatim."
            ),
        )


def build_rag_retriever(loader: Optional[ReferencesLoader] = None) -> RagRetriever:
    return RagRetriever(loader or ReferencesLoader())
