"""Type-safe configuration model for the Volleyball Strategy Advisor skill.

Configuration is layered in this precedence (highest first):
    1. Environment variables (prefixed ``VOLLEYBALL_``)
    2. Local ``config/defaults.yaml`` (or ``config/local.yaml`` if present)
    3. Hard-coded sensible defaults defined in this module.

The model is intentionally dependency-free (stdlib only) so the skill can be
imported in minimal environments. ``Settings`` is an immutable dataclass;
mutate through ``reload_settings()`` which rebuilds from the environment.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict, replace
from pathlib import Path
from typing import Any, Dict, Optional

try:  # Optional YAML support - degrades gracefully.
    import yaml  # type: ignore

    _HAS_YAML = True
except Exception:  # pragma: no cover - exercised only without pyyaml
    _HAS_YAML = False


_CONFIG_DIR = Path(__file__).resolve().parent
_DEFAULTS_FILE = _CONFIG_DIR / "defaults.yaml"
_LOCAL_FILE = _CONFIG_DIR / "local.yaml"


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    s = str(value).strip().lower()
    return s in {"1", "true", "yes", "y", "on"}


def _coerce_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _coerce_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class LLMSettings:
    """Parameters that govern the underlying language-model call."""

    provider: str = "openai"
    model: str = "gpt-4o-mini"
    temperature: float = 0.2
    max_tokens: int = 2048
    timeout_seconds: float = 30.0
    max_retries: int = 3
    retry_backoff_base: float = 1.5

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FeatureFlags:
    """System-wide feature flags toggling optional behaviours."""

    enable_chain_of_thought_routing: bool = True
    enable_fallback_to_generic: bool = True
    enable_structured_logging: bool = True
    enable_metrics_evaluation: bool = True
    enable_opponent_analysis: bool = True
    enable_training_design: bool = True
    enforce_guardrails: bool = True
    include_citations: bool = True
    strict_schema_validation: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PathSettings:
    """Resolved filesystem layout used by the skill runtime."""

    root: Path = Path(__file__).resolve().parent.parent
    references_dir: Path = field(init=False)
    assets_dir: Path = field(init=False)
    tools_dir: Path = field(init=False)
    hooks_dir: Path = field(init=False)
    scripts_dir: Path = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "references_dir", self.root / "references")
        object.__setattr__(self, "assets_dir", self.root / "assets")
        object.__setattr__(self, "tools_dir", self.root / "tools")
        object.__setattr__(self, "hooks_dir", self.root / "hooks")
        object.__setattr__(self, "scripts_dir", self.root / "scripts")

    def to_dict(self) -> Dict[str, Any]:
        return {k: str(v) for k, v in asdict(self).items()}


@dataclass(frozen=True)
class Settings:
    """Top-level configuration container."""

    environment: str = "development"
    log_level: str = "INFO"
    llm: LLMSettings = field(default_factory=LLMSettings)
    flags: FeatureFlags = field(default_factory=FeatureFlags)
    paths: PathSettings = field(default_factory=PathSettings)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "environment": self.environment,
            "log_level": self.log_level,
            "llm": self.llm.to_dict(),
            "flags": self.flags.to_dict(),
            "paths": self.paths.to_dict(),
        }

    def with_overrides(self, **overrides: Any) -> "Settings":
        return replace(self, **overrides)


def _load_yaml_file(path: Path) -> Dict[str, Any]:
    if not _HAS_YAML or not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        return {}
    return data


def _deep_merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for key, value in over.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _set_dotted(target: Dict[str, Any], dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    node = target
    for key in keys[:-1]:
        node = node.setdefault(key, {})
    node[keys[-1]] = value


def _apply_env_overrides(raw: Dict[str, Any]) -> Dict[str, Any]:
    env = os.environ
    mapping = {
        "VOLLEYBALL_ENVIRONMENT": ("environment", str),
        "VOLLEYBALL_LOG_LEVEL": ("log_level", str),
        "VOLLEYBALL_LLM_PROVIDER": ("llm.provider", str),
        "VOLLEYBALL_LLM_MODEL": ("llm.model", str),
        "VOLLEYBALL_LLM_TEMPERATURE": ("llm.temperature", float),
        "VOLLEYBALL_LLM_MAX_TOKENS": ("llm.max_tokens", int),
        "VOLLEYBALL_LLM_TIMEOUT": ("llm.timeout_seconds", float),
        "VOLLEYBALL_LLM_MAX_RETRIES": ("llm.max_retries", int),
        "VOLLEYBALL_FLAG_COT_ROUTING": ("flags.enable_chain_of_thought_routing", bool),
        "VOLLEYBALL_FLAG_FALLBACK": ("flags.enable_fallback_to_generic", bool),
        "VOLLEYBALL_FLAG_LOGGING": ("flags.enable_structured_logging", bool),
        "VOLLEYBALL_FLAG_METRICS": ("flags.enable_metrics_evaluation", bool),
        "VOLLEYBALL_FLAG_OPPONENT": ("flags.enable_opponent_analysis", bool),
        "VOLLEYBALL_FLAG_TRAINING": ("flags.enable_training_design", bool),
        "VOLLEYBALL_FLAG_GUARDRAILS": ("flags.enforce_guardrails", bool),
        "VOLLEYBALL_FLAG_CITATIONS": ("flags.include_citations", bool),
        "VOLLEYBALL_FLAG_STRICT_SCHEMA": ("flags.strict_schema_validation", bool),
    }
    for env_key, (path, cast) in mapping.items():
        if env_key not in env:
            continue
        value = env[env_key]
        if cast is bool:
            value = _parse_bool(value)
        elif cast is float:
            value = _coerce_float(value, 0.0)
        elif cast is int:
            value = _coerce_int(value, 0)
        _set_dotted(raw, path, value)
    return raw


def _build_llm(data: Dict[str, Any]) -> LLMSettings:
    llm = data.get("llm", {}) or {}
    return LLMSettings(
        provider=str(llm.get("provider", "openai")),
        model=str(llm.get("model", "gpt-4o-mini")),
        temperature=_coerce_float(llm.get("temperature", 0.2), 0.2),
        max_tokens=_coerce_int(llm.get("max_tokens", 2048), 2048),
        timeout_seconds=_coerce_float(llm.get("timeout_seconds", 30.0), 30.0),
        max_retries=_coerce_int(llm.get("max_retries", 3), 3),
        retry_backoff_base=_coerce_float(llm.get("retry_backoff_base", 1.5), 1.5),
    )


def _build_flags(data: Dict[str, Any]) -> FeatureFlags:
    flags = data.get("flags", {}) or {}
    return FeatureFlags(
        enable_chain_of_thought_routing=_parse_bool(
            flags.get("enable_chain_of_thought_routing", True)
        ),
        enable_fallback_to_generic=_parse_bool(flags.get("enable_fallback_to_generic", True)),
        enable_structured_logging=_parse_bool(flags.get("enable_structured_logging", True)),
        enable_metrics_evaluation=_parse_bool(flags.get("enable_metrics_evaluation", True)),
        enable_opponent_analysis=_parse_bool(flags.get("enable_opponent_analysis", True)),
        enable_training_design=_parse_bool(flags.get("enable_training_design", True)),
        enforce_guardrails=_parse_bool(flags.get("enforce_guardrails", True)),
        include_citations=_parse_bool(flags.get("include_citations", True)),
        strict_schema_validation=_parse_bool(flags.get("strict_schema_validation", True)),
    )


def build_settings() -> Settings:
    defaults = _load_yaml_file(_DEFAULTS_FILE)
    local = _load_yaml_file(_LOCAL_FILE)
    merged = _deep_merge(defaults, local)
    merged = _apply_env_overrides(merged)
    return Settings(
        environment=str(merged.get("environment", "development")),
        log_level=str(merged.get("log_level", "INFO")),
        llm=_build_llm(merged),
        flags=_build_flags(merged),
    )


_SETTINGS_CACHE: Optional[Settings] = None


def get_settings() -> Settings:
    global _SETTINGS_CACHE
    if _SETTINGS_CACHE is None:
        _SETTINGS_CACHE = build_settings()
    return _SETTINGS_CACHE


def reload_settings() -> Settings:
    global _SETTINGS_CACHE
    _SETTINGS_CACHE = build_settings()
    return _SETTINGS_CACHE


def export_settings_json(settings: Settings) -> str:
    return json.dumps(settings.to_dict(), indent=2, sort_keys=True)
