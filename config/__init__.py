"""Volleyball Strategy Advisor - Configuration package.

Provides a single, type-safe, validated ``Settings`` object that aggregates all
runtime configuration for the skill: environment variables, LLM parameters, and
system-wide feature flags. Use ``get_settings()`` to obtain a cached singleton.

Import-safe with zero third-party runtime dependencies for the core
configuration layer (only stdlib). Optional YAML support degrades gracefully
when ``pyyaml`` is not installed.
"""

from .settings import Settings, get_settings, reload_settings
from .schema import SkillConfigSchema

__all__ = ["Settings", "get_settings", "reload_settings", "SkillConfigSchema"]
