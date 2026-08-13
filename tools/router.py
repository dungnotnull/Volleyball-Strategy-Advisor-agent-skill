"""Chain-of-thought router.

Classifies a free-text request into one or more specialist tools using a
deterministic, explainable scoring model. The router emits a visible
"chain-of-thought" trace so the user can audit why a tool was selected -
satisfying the "name the framework/reasoning" requirement in CLAUDE.md.

The classifier is keyword + synonym + structural scoring. It deliberately
avoids any external LLM dependency so the skill runs deterministically and
offline; an LLM-backed override can be plugged in via ``Router(llm=...)``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from .base import ToolContext
from .registry import ToolRegistry


# Tool name -> list of intent signatures (keyword, weight, synonyms).
_INTENT_SIGNATURES: Dict[str, List[Tuple[str, float, Tuple[str, ...]]]] = {
    "offensive_system": [
        ("offensive system", 3.0, ("offence system", "rotation system", "rotation offense")),
        ("5-1", 2.5, ("5-1 offense", "5-1 system", "five-one")),
        ("6-2", 2.5, ("6-2 offense", "6-2 system", "six-two")),
        ("4-2", 2.5, ("4-2 offense", "4-2 system", "four-two")),
        ("setter", 1.5, ("setter rotation", "single setter", "two setter", "setters")),
        ("rotation", 1.2, ("rotational pattern", "serving rotation", "lineup")),
        ("hitter", 1.0, ("outside hitter", "opposite", "middle hitter", "pin hitter")),
        ("offense", 1.5, ("offence", "attack system", "attack scheme", "attacking system")),
    ],
    "serve_receive": [
        ("serve receive", 3.0, ("serve-receive", "reception", "passing formation")),
        ("passing", 2.5, ("passer", "pass formation", "receive formation")),
        (
            "formation",
            1.5,
            ("w formation", "u formation", "overlap formation", "3-person", "2-person"),
        ),
        ("libero", 1.2, ("libero passing", "libero reception")),
        ("serve", 1.0, ("float serve", "jump serve", "short serve", "reception quality")),
    ],
    "blocking": [
        ("blocking", 3.0, ("block scheme", "block scheme", "blocker")),
        ("read blocking", 3.0, ("read block", "react block", "read and react")),
        ("commit blocking", 3.0, ("commit block", "bunch block", "commit-and-seal")),
        ("double block", 1.5, ("triple block", "block coverage", "seam block")),
        ("net defense", 1.2, ("net play", "block timing")),
    ],
    "defense": [
        ("defense", 3.0, ("defence", "defensive system", "back-row defense")),
        ("back-row", 2.5, ("back row", "backcourt", "back court defense")),
        ("perimeter", 1.5, ("perimeter defense", "rotation defense", "man-up defense")),
        ("digging", 1.5, ("dig", "dig defense", "defensive coverage")),
        ("tip coverage", 1.0, ("dump coverage", "deep defense")),
    ],
    "analytics": [
        ("side out", 3.0, ("side-out", "sideout percentage", "side-out percentage")),
        ("hitting efficiency", 3.0, ("attack efficiency", "hitting percentage", "kill efficiency")),
        (
            "reception quality",
            2.5,
            ("passing quality", "positive reception", "excellent reception"),
        ),
        (
            "performance",
            2.0,
            ("performance indicator", "kpi", "match analytics", "match statistics"),
        ),
        ("kill", 1.0, ("kill percentage", "kill rate", "ace rate", "block stuff")),
    ],
    "training": [
        (
            "training plan",
            3.0,
            ("session plan", "training session", "training programme", "practice plan"),
        ),
        ("periodization", 3.0, ("periodisation", "training cycle", "macrocycle", "microcycle")),
        ("training load", 2.0, ("session load", "workload", "rpe")),
        ("conditioning", 1.5, ("fitness", "physical preparation", "plyometric")),
        ("microcycle", 1.5, ("micro-cycle", "weekly plan", "taper")),
    ],
    "opponent": [
        (
            "opponent analysis",
            3.0,
            ("opposition analysis", "scout the opposition", "scouting report"),
        ),
        ("exploit", 2.0, ("weakness", "vulnerability", "exploitable")),
        ("tendency", 2.0, ("tendencies", "patterns", "habits", "setter tendency")),
        ("adjustment", 1.5, ("tactical adjustment", "in-game adjustment", "in-match adjustment")),
        ("match review", 1.5, ("video analysis", "footage review", "scouting")),
    ],
    "plan": [
        (
            "overall strategy",
            2.5,
            ("game plan", "match strategy", "tactical plan", "complete plan"),
        ),
        (
            "multi-area",
            2.0,
            ("whole-game", "complete game plan", "full strategy", "entire game plan"),
        ),
    ],
}

# Gate-flag mapping: tools disabled by flags are removed from candidates.
_FLAG_GATE: Dict[str, str] = {
    "analytics": "enable_metrics_evaluation",
    "training": "enable_training_design",
    "opponent": "enable_opponent_analysis",
}


@dataclass
class Route:
    tool: str
    score: float
    matched: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"tool": self.tool, "score": round(self.score, 3), "matched": self.matched}


@dataclass
class RoutingDecision:
    """Full explainable routing outcome, including the chain-of-thought trace."""

    selected: List[Route]
    chain_of_thought: List[str]
    fallback: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "selected": [r.to_dict() for r in self.selected],
            "chain_of_thought": self.chain_of_thought,
            "fallback": self.fallback,
        }


class Router:
    """Selects tool(s) for a request via explainable scoring + chain-of-thought."""

    def __init__(
        self,
        registry: ToolRegistry,
        llm: Optional[Callable[[str, List[str]], Dict[str, float]]] = None,
    ) -> None:
        self.registry = registry
        self.llm = llm

    def classify(self, request: str, ctx: ToolContext) -> Dict[str, float]:
        """Return a {tool_name: score} map for ``request``."""
        if self.llm is not None:
            try:
                return self.llm(request, sorted(_INTENT_SIGNATURES))
            except Exception as exc:  # pragma: no cover - defensive
                ctx.log(40, "router.llm_failed", error=str(exc))
        text = re.sub(r"\s+", " ", request.lower().replace("-", " ")).strip()
        scores: Dict[str, float] = {name: 0.0 for name in _INTENT_SIGNATURES}
        for tool, sigs in _INTENT_SIGNATURES.items():
            for key, weight, synonyms in sigs:
                if key in text:
                    scores[tool] += weight
                for syn in synonyms:
                    if syn in text:
                        scores[tool] += weight * 0.6
        if len(text) > 0:
            scale = min(1.0, 60.0 / len(text))
            for name in scores:
                scores[name] *= 1.0 + (0.2 * scale)
        return scores

    def route(self, request: str, ctx: ToolContext, top_k: int = 6) -> RoutingDecision:
        """Produce an explainable routing decision for a natural-language request."""
        chain: List[str] = []
        chain.append(f"Received request: {request[:200].strip()!r}")
        scores = self.classify(request, ctx)

        gated = []
        for tool, flag in _FLAG_GATE.items():
            if not getattr(ctx.settings.flags, flag, False):
                scores[tool] = 0.0
                gated.append((tool, flag))
        if gated:
            chain.append("Flag-gated out: " + ", ".join(f"{t}({f})" for t, f in gated))

        ranked = sorted(
            ((name, score) for name, score in scores.items() if score > 0.0),
            key=lambda x: x[1],
            reverse=True,
        )
        chain.append(
            "Scored intents: " + (", ".join(f"{n}={s:.2f}" for n, s in ranked) or "(none)")
        )

        selected: List[Route] = []
        matched_by_tool: Dict[str, List[str]] = {n: [] for n, _ in ranked}
        norm = re.sub(r"\s+", " ", request.lower().replace("-", " ")).strip()
        for tool, _score in ranked:
            for key, _unused, synonyms in _INTENT_SIGNATURES[tool]:
                if key in norm:
                    matched_by_tool[tool].append(key)
                matched_by_tool[tool].extend(
                    s for s in synonyms if s in norm and s not in matched_by_tool[tool]
                )

        if ranked:
            max_score = ranked[0][1]
            abs_floor = 0.5
            rel_floor = 0.30 * max_score
            selected_names: List[str] = []
            for name, score in ranked[:top_k]:
                if score >= abs_floor and score >= rel_floor:
                    selected_names.append(name)
            if not selected_names:
                selected_names = [ranked[0][0]]
            specialists = [n for n in selected_names if n != "plan"]
            if len(specialists) >= 2 and "plan" in selected_names:
                selected_names.remove("plan")
                chain.append("Dropped orchestration tool 'plan' (>=2 specialists selected).")
            ranked_map = dict(ranked)
            for name in selected_names:
                selected.append(Route(name, ranked_map[name], matched_by_tool[name]))
            chain.append(
                f"Selected {len(selected)} tool(s): " + ", ".join(r.tool for r in selected)
            )
            fallback = False
        else:
            chain.append("No specific intent matched - falling back to generic 'plan'.")
            plan = self.registry.get("plan")
            if plan is not None and ctx.settings.flags.enable_fallback_to_generic:
                selected.append(Route("plan", 0.0, ["fallback"]))
                fallback = True
            else:
                fallback = True

        if not getattr(ctx.settings.flags, "enable_chain_of_thought_routing", True):
            chain = []
        return RoutingDecision(selected=selected, chain_of_thought=chain, fallback=fallback)

    def resolve_tools(self, decision: RoutingDecision, ctx: ToolContext) -> List:
        """Convert a routing decision into concrete Tool instances from the registry."""
        resolved = []
        for route in decision.selected:
            tool = self.registry.get(route.tool)
            if tool is None:
                ctx.log(40, "router.unknown_tool", tool=route.tool)
                continue
            resolved.append(tool)
        return resolved
