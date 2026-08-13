"""Tests for the RAG-grounded generation layer."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from references import ReferencesLoader
from tools.rag import RagRetriever, TOOL_GROUNDING_MAP, _term_overlap, _tokenise
from tools.citations import KNOWN_CITATIONS
from tools.runner import advise


def _loader():
    return ReferencesLoader()


def test_all_tactical_tools_mapped():
    for tool in [
        "offensive_system",
        "serve_receive",
        "blocking",
        "defense",
        "analytics",
        "training",
        "opponent",
    ]:
        assert tool in TOOL_GROUNDING_MAP, tool


def test_references_have_extractable_principles():
    loader = _loader()
    for name in [
        "offensive_system",
        "serve_receive",
        "blocking",
        "defense_formations",
        "analytics_metrics",
        "periodization",
        "opponent_analysis",
    ]:
        doc = loader.get(name)
        assert doc is not None, name
        assert doc.methodology, f"{name}: methodology missing"
        assert len(doc.principles()) >= 3, f"{name}: too few principles"
        assert len(doc.checklist()) >= 3, f"{name}: too few checklist items"
        assert len(doc.citation_lines()) >= 1, f"{name}: no citations"


def test_rag_grounds_each_tool():
    rag = RagRetriever(_loader(), k_principles=3)
    for tool in TOOL_GROUNDING_MAP:
        g = rag.ground_tool(tool)
        assert g is not None, tool
        assert g.primary_reference
        assert g.methodology
        assert len(g.retrieved_principles) == 3, tool
        assert len(g.applied_checklist) >= 1, tool
        for p in g.retrieved_principles:
            assert isinstance(p["principle"], str) and len(p["principle"]) > 10
            assert isinstance(p["relevance"], float)


def test_rag_relevance_ordering():
    rag = RagRetriever(_loader(), k_principles=3)
    g = rag.ground_tool("blocking")
    rels = [p["relevance"] for p in g.retrieved_principles]
    assert rels == sorted(rels, reverse=True)


def test_rag_returns_none_for_unmapped_tool():
    rag = RagRetriever(_loader())
    assert rag.ground_tool("plan") is None
    assert rag.ground_tool("guardrail") is None


def test_grounding_source_citations_resolve_to_registry():
    """Every RAG grounding source_citation must exist in the canonical registry
    (no fabricated grounding sources)."""
    rag = RagRetriever(_loader())
    for tool in TOOL_GROUNDING_MAP:
        g = rag.ground_tool(tool)
        assert g is not None, tool
        for cite in g.source_citations:
            assert cite in KNOWN_CITATIONS.values(), (
                f"{tool}: fabricated grounding citation {cite!r}"
            )


def test_term_overlap_basic():
    toks = _tokenise("read commit blocking setter tempo")
    assert _term_overlap("the read block reacts to the deceptive setter", toks) > 0
    assert _term_overlap("nothing relevant here about cooking", toks) == 0.0


def test_runtime_attaches_grounding():
    result = advise(
        "Design an offensive system for a two-setter roster with fast tempo",
        roster_profile={
            "setters_available": 2,
            "setter_quality": "high",
            "hitter_depth": "high",
            "attack_tempo": "fast",
        },
    )
    assert "grounding" in result
    assert "offensive_system" in result["grounding"]
    sec = result["sections"]["offensive_system"]
    assert "grounding" in sec
    g = sec["grounding"]
    assert g["primary_reference"] == "offensive_system"
    assert g["methodology"]
    assert g["retrieved_principles"]
    assert g["applied_checklist"]


def test_grounding_does_not_fabricate_references():
    loader = _loader()
    real_principles = set()
    for name in [
        "offensive_system",
        "serve_receive",
        "blocking",
        "defense_formations",
        "analytics_metrics",
        "periodization",
        "opponent_analysis",
    ]:
        for p in loader.get(name).principles():
            real_principles.add(p)
    result = advise(
        "Build a complete game plan: offense, serve receive, blocking, defense",
        roster_profile={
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
        },
    )
    for sec_name, sec in result["sections"].items():
        g = sec.get("grounding")
        if not g:
            continue
        for p in g["retrieved_principles"]:
            assert p["principle"] in real_principles, f"{sec_name}: fabricated principle"


def test_grounding_serialisable():
    import json

    result = advise(
        "Design a blocking scheme",
        roster_profile={
            "block_height": "high",
            "block_timing": "high",
            "court_awareness": "high",
            "opp_attack_tempo": "fast",
            "opp_setter_tendency": "predictable",
            "opp_attack_diversity": "low",
        },
    )
    json.dumps(result)


if __name__ == "__main__":
    mod = sys.modules[__name__]
    fns = [v for k, v in sorted(vars(mod).items()) if k.startswith("test_") and callable(v)]
    failures = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:
            failures += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(fns) - failures}/{len(fns)} passed")
    sys.exit(0 if failures == 0 else 1)
