"""End-to-end skill runtime - request -> route -> tools -> guard -> response.

This is the single entry point an orchestrating agent (or SKILL.md body) calls.
It performs chain-of-thought routing, dispatches to one or more specialist
tools, runs the guardrail tool, fires lifecycle hooks, and emits events.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from config.settings import Settings, get_settings
from hooks.events import EventBus
from hooks.lifecycle import LifecycleHooks, default_hooks
from references import ReferencesLoader
from .base import ToolContext, ToolError
from .registry import ToolRegistry, build_default_registry
from .router import Router
from .llm_adapter import get_optional_llm_classifier
from .rag import RagRetriever
from .token_budget import OutputMode, compact_result

_logger = logging.getLogger("volleyball.runtime")


@dataclass
class RunResult:
    request: str
    routing: Dict[str, Any] = field(default_factory=dict)
    sections: Dict[str, Any] = field(default_factory=dict)
    guardrails: List[str] = field(default_factory=list)
    grounding: Dict[str, Any] = field(default_factory=dict)
    disclaimer: str = ""
    chain_of_thought: List[str] = field(default_factory=list)
    fallback: bool = False
    request_id: str = ""
    errors: List[str] = field(default_factory=list)
    output_mode: str = "full"
    estimated_tokens: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request": self.request,
            "request_id": self.request_id,
            "routing": self.routing,
            "chain_of_thought": self.chain_of_thought,
            "fallback": self.fallback,
            "sections": self.sections,
            "guardrails": self.guardrails,
            "grounding": self.grounding,
            "disclaimer": self.disclaimer,
            "errors": self.errors,
            "output_mode": self.output_mode,
            "estimated_tokens": self.estimated_tokens,
        }


class VolleyballStrategyRuntime:
    """Owns the registry, router, references loader, and event bus."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings  # None => resolve live each run (env/flag changes propagate)
        self.registry: ToolRegistry = build_default_registry()
        self.router = Router(self.registry, llm=get_optional_llm_classifier())
        self.references = ReferencesLoader()
        self.events = EventBus()
        self.rag = RagRetriever(self.references)
        self.hooks = default_hooks(LifecycleHooks(self.events))

    def run(
        self,
        request: str,
        roster_profile: Optional[Dict[str, Any]] = None,
        explicit_tools: Optional[List[str]] = None,
        output_mode: str = "full",
        token_budget: Optional[int] = None,
    ) -> RunResult:
        settings = self.settings if self.settings is not None else get_settings()
        ctx = ToolContext(
            settings=settings,
            references=self.references,
            events=self.events,
        )
        self.hooks.fire_pre_run(ctx)

        result = RunResult(request=request, request_id=ctx.request_id)

        try:
            if explicit_tools:
                decision = None
                tools = [self.registry.require(t) for t in explicit_tools]
                result.chain_of_thought = [f"Explicitly requested tools: {explicit_tools}"]
                result.fallback = False
            else:
                decision = self.router.route(request, ctx)
                result.routing = decision.to_dict()
                result.chain_of_thought = decision.chain_of_thought
                result.fallback = decision.fallback
                tools = self.router.resolve_tools(decision, ctx)

            if not tools:
                result.errors.append("No tools resolved for request.")
                self.hooks.fire_error(ctx, ToolError("no tools resolved"))
                return result

            for tool in tools:
                try:
                    payload = self._build_tool_payload(tool.name, request, roster_profile or {})
                    output = tool(payload, ctx)
                except ToolError as exc:
                    result.errors.append(f"[{tool.name}] {exc}")
                    continue
                grounding = self.rag.ground_tool(tool.name)
                if grounding is not None:
                    output["grounding"] = grounding.to_dict()
                    result.grounding[tool.name] = {
                        "primary_reference": grounding.primary_reference,
                        "methodology": grounding.methodology,
                        "n_principles": len(grounding.retrieved_principles),
                        "grounding_note": grounding.grounding_note,
                    }
                guarded = self._apply_guardrail(output, ctx)
                result.sections[tool.name] = guarded
        except Exception as exc:  # pragma: no cover - defensive
            self.hooks.fire_error(ctx, exc)
            result.errors.append(f"runtime: {exc}")
        finally:
            self.hooks.fire_post_run(ctx, result.to_dict())

        if result.sections:
            first = next(iter(result.sections.values()))
            result.guardrails = first.get("guardrails", [])
            result.disclaimer = first.get("disclaimer", "")

        # Context-window management: render at the requested output mode and
        # progressively compact to fit a token budget if one is supplied.
        try:
            mode = OutputMode(output_mode)
        except ValueError:
            mode = OutputMode.FULL
        rendered = compact_result(result.to_dict(), mode=mode, token_budget=token_budget)
        result.output_mode = rendered.get("output_mode", mode.value)
        result.estimated_tokens = rendered.get("estimated_tokens", 0)
        # Re-sync the trimmed fields back onto the result object so callers
        # reading the dataclass see the budgeted view.
        result.sections = rendered.get("sections", result.sections)
        result.chain_of_thought = rendered.get("chain_of_thought", result.chain_of_thought)
        result.guardrails = rendered.get("guardrails", result.guardrails)
        if "budget_exceeded" in rendered:
            result.errors.append("token_budget_exceeded: output truncated to executive mode")
        return result

    def _build_tool_payload(
        self, tool_name: str, request: str, roster_profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Construct a tool's required input payload from request + profile."""
        p = roster_profile or {}
        if tool_name == "offensive_system":
            return {
                "roster_profile": {
                    "setters_available": p.get("setters_available", 1),
                    "setter_quality": p.get("setter_quality", "medium"),
                    "hitter_depth": p.get("hitter_depth", "medium"),
                    "attack_tempo": p.get("attack_tempo", "medium"),
                    "team_level": p.get("team_level", "competitive"),
                }
            }
        if tool_name == "serve_receive":
            return {
                "passer_quality": p.get("passer_quality", "medium"),
                "opponent_serve": p.get("opponent_serve", "hybrid"),
                "formation": p.get("formation", "any"),
                "libero_receiving": p.get("libero_receiving", True),
            }
        if tool_name == "blocking":
            return {
                "blocker_capability": {
                    "block_height": p.get("block_height", "medium"),
                    "timing": p.get("block_timing", "medium"),
                    "court_awareness": p.get("court_awareness", "medium"),
                },
                "opponent_attack": {
                    "attack_tempo": p.get("opp_attack_tempo", "medium"),
                    "attack_diversity": p.get("opp_attack_diversity", "medium"),
                    "setter_tendency": p.get("opp_setter_tendency", "balanced"),
                },
            }
        if tool_name == "defense":
            return {
                "squad_profile": {
                    "dig_skill": p.get("dig_skill", "medium"),
                    "court_coverage": p.get("court_coverage", "medium"),
                    "libero_quality": p.get("libero_quality", "medium"),
                    "communication": p.get("communication", "medium"),
                },
                "opponent_profile": {
                    "attack_zones": p.get("opp_attack_zones", "balanced"),
                    "tip_frequency": p.get("opp_tip_frequency", "medium"),
                    "attack_tempo": p.get("opp_attack_tempo", "medium"),
                },
            }
        if tool_name == "analytics":
            return {
                "metrics": p.get(
                    "metrics",
                    {
                        "side_out_percentage": 55,
                        "hitting_efficiency": 0.30,
                        "reception_quality": 60,
                    },
                )
            }
        if tool_name == "training":
            return {
                "tactical_objective": p.get("tactical_objective", "offensive_system_execution"),
                "week_in_cycle": p.get("week_in_cycle", 1),
                "days_per_week": p.get("days_per_week", 3),
                "match_day_offset": p.get("match_day_offset", 7),
                "squad_load_capacity": p.get("squad_load_capacity", "medium"),
            }
        if tool_name == "opponent":
            return {
                "opponent_tendencies": p.get(
                    "opponent_tendencies",
                    {
                        "setter_tendency": "balanced",
                        "attack_distribution": "balanced",
                        "serve_type": "hybrid",
                        "block_readiness": "medium",
                        "tip_frequency": "medium",
                    },
                )
            }
        if tool_name == "plan":
            return {
                "request": request,
                "roster_profile": p,
                "areas": p.get(
                    "areas", ["offensive_system", "serve_receive", "blocking", "defense"]
                ),
            }
        if tool_name == "guardrail":
            return {"tool_output": {}, "add_disclaimer": True}
        return {"roster_profile": p}

    def _apply_guardrail(self, output: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        guardrail = self.registry.get("guardrail")
        if guardrail is None or not ctx.settings.flags.enforce_guardrails:
            return output
        try:
            return guardrail({"tool_output": output, "add_disclaimer": True}, ctx)["guarded_output"]
        except ToolError as exc:
            _logger.warning("guardrail failed: %s", exc)
            return output


_runtime: Optional[VolleyballStrategyRuntime] = None


def get_runtime() -> VolleyballStrategyRuntime:
    global _runtime
    if _runtime is None:
        _runtime = VolleyballStrategyRuntime()
    return _runtime


def advise(
    request: str,
    roster_profile: Optional[Dict[str, Any]] = None,
    explicit_tools: Optional[List[str]] = None,
    output_mode: str = "full",
    token_budget: Optional[int] = None,
) -> Dict[str, Any]:
    """Convenience entry: run the skill and return a JSON-serialisable dict.

    ``output_mode`` is one of "full" / "compact" / "executive"; when
    ``token_budget`` is set the result is progressively compacted to fit.
    """
    from hooks.logging_utils import configure_logging

    configure_logging()
    return (
        get_runtime()
        .run(
            request,
            roster_profile,
            explicit_tools,
            output_mode=output_mode,
            token_budget=token_budget,
        )
        .to_dict()
    )
