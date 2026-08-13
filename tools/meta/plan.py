"""Plan tool - orchestration meta-tool.

When routing falls back or the request spans multiple tactical areas, the
plan tool fans out to several specialist tools and aggregates their results
into a single, structured game plan. It is the fallback tool for the router.
"""

from __future__ import annotations

from typing import Any, Dict, List

from ..base import Tool, ToolContext, ToolError


class PlanTool(Tool):
    name = "plan"
    description = (
        "Orchestration tool: produces a unified tactical game plan by "
        "sequencing relevant specialist tools for multi-area requests."
    )
    category = "meta"
    input_schema = {
        "type": "object",
        "required": ["request", "roster_profile"],
        "properties": {
            "request": {"type": "string", "minLength": 3},
            "roster_profile": {"type": "object"},
            "areas": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": [
                        "offensive_system",
                        "serve_receive",
                        "blocking",
                        "defense",
                        "analytics",
                        "training",
                        "opponent",
                    ],
                },
            },
        },
    }
    output_schema = {
        "type": "object",
        "required": ["game_plan", "methodology"],
        "properties": {
            "game_plan": {"type": "object"},
            "methodology": {"type": "string"},
            "guardrails": {"type": "array", "items": {"type": "string"}},
        },
    }

    def run(self, payload: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
        from ..registry import ToolRegistry

        request = payload["request"]
        profile = payload["roster_profile"]
        areas: List[str] = payload.get(
            "areas", ["offensive_system", "serve_receive", "blocking", "defense"]
        )

        registry: ToolRegistry = getattr(ctx, "_registry", None)  # type: ignore
        if registry is None:
            from ..registry import build_default_registry

            registry = build_default_registry()
            object.__setattr__(ctx, "_registry", registry)

        game_plan: Dict[str, Any] = {"request": request, "sections": {}}
        for area in areas:
            tool = registry.get(area)
            if tool is None:
                continue
            try:
                tool_payload = self._build_payload(area, profile)
                result = tool(tool_payload, ctx)
            except ToolError as exc:
                game_plan["sections"][area] = {"error": str(exc)}
                continue
            try:
                from ..rag import RagRetriever

                if ctx.references is not None:
                    rag = RagRetriever(ctx.references)
                    grounding = rag.ground_tool(area)
                    if grounding is not None:
                        result["grounding"] = grounding.to_dict()
            except Exception as rag_exc:  # pragma: no cover - defensive
                ctx.log(40, "plan.rag_failed", area=area, error=str(rag_exc))
            game_plan["sections"][area] = result

        return {
            "game_plan": game_plan,
            "methodology": "Cross-framework orchestration (offensive system + serve-receive + blocking + defense + analytics + training + opponent)",
            "guardrails": [
                "When areas conflict (e.g., aggressive serve-receive transition vs weak passing), favour the area flagged as priority by routing.",
                "Validate the combined plan against the roster profile; do not select structures the squad cannot field.",
                "Treat as a planning aid; confirm with footage and live match context.",
            ],
        }

    @staticmethod
    def _build_payload(area: str, profile: Dict[str, Any]) -> Dict[str, Any]:
        if area == "offensive_system":
            return {
                "roster_profile": {
                    "setters_available": profile.get("setters_available", 1),
                    "setter_quality": profile.get("setter_quality", "medium"),
                    "hitter_depth": profile.get("hitter_depth", "medium"),
                    "attack_tempo": profile.get("attack_tempo", "medium"),
                    "team_level": profile.get("team_level", "competitive"),
                }
            }
        if area == "serve_receive":
            return {
                "passer_quality": profile.get("passer_quality", "medium"),
                "opponent_serve": profile.get("opponent_serve", "hybrid"),
                "formation": profile.get("formation", "any"),
                "libero_receiving": profile.get("libero_receiving", True),
            }
        if area == "blocking":
            return {
                "blocker_capability": {
                    "block_height": profile.get("block_height", "medium"),
                    "timing": profile.get("block_timing", "medium"),
                    "court_awareness": profile.get("court_awareness", "medium"),
                },
                "opponent_attack": {
                    "attack_tempo": profile.get("opp_attack_tempo", "medium"),
                    "attack_diversity": profile.get("opp_attack_diversity", "medium"),
                    "setter_tendency": profile.get("opp_setter_tendency", "balanced"),
                },
            }
        if area == "defense":
            return {
                "squad_profile": {
                    "dig_skill": profile.get("dig_skill", "medium"),
                    "court_coverage": profile.get("court_coverage", "medium"),
                    "libero_quality": profile.get("libero_quality", "medium"),
                    "communication": profile.get("communication", "medium"),
                },
                "opponent_profile": {
                    "attack_zones": profile.get("opp_attack_zones", "balanced"),
                    "tip_frequency": profile.get("opp_tip_frequency", "medium"),
                    "attack_tempo": profile.get("opp_attack_tempo", "medium"),
                },
            }
        if area == "analytics":
            return {
                "metrics": profile.get(
                    "metrics",
                    {
                        "side_out_percentage": 55,
                        "hitting_efficiency": 0.30,
                        "reception_quality": 60,
                    },
                )
            }
        if area == "training":
            return {
                "tactical_objective": profile.get(
                    "tactical_objective", "offensive_system_execution"
                ),
                "week_in_cycle": profile.get("week_in_cycle", 1),
                "days_per_week": profile.get("days_per_week", 3),
                "match_day_offset": profile.get("match_day_offset", 7),
                "squad_load_capacity": profile.get("squad_load_capacity", "medium"),
            }
        if area == "opponent":
            return {
                "opponent_tendencies": profile.get(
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
        return {"roster_profile": profile}
