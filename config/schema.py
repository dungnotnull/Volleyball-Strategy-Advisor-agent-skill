"""Runtime schema validation for skill configuration and tool contracts.

Provides a lightweight, dependency-free JSON-schema-like validator used by tools
and the registry to enforce input/output contracts. Mirrors the JSON Schemas
stored under ``assets/schemas/`` so the contract is single-sourced.

Supported keywords: type, enum, const, required, properties, additionalProperties
(false | schema), items, minimum, maximum, minLength, maxLength, minItems,
maxItems, minProperties, maxProperties, oneOf, anyOf.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


class ValidationError(Exception):
    """Raised when a value does not satisfy a declared schema."""


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def _is_int(value: Any) -> bool:
    # bool is a subclass of int in Python; exclude it explicitly.
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _type_ok(value: Any, type_name: str) -> bool:
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return _is_int(value)
    if type_name == "boolean":
        return _is_bool(value)
    if type_name == "number":
        return _is_number(value)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "object":
        return isinstance(value, dict)
    return False


def validate(value: Any, schema: Dict[str, Any], path: str = "$") -> None:
    """Validate ``value`` against a JSON-schema subset (see module docstring)."""
    # const: exact equality.
    if "const" in schema and value != schema["const"]:
        raise ValidationError(f"{path}: value {value!r} != const {schema['const']!r}")

    # enum: membership.
    if "enum" in schema and value not in schema["enum"]:
        raise ValidationError(f"{path}: value {value!r} not in enum {schema['enum']!r}")

    # oneOf / anyOf: combinatorial subschemas.
    if "oneOf" in schema:
        matches = 0
        for idx, sub in enumerate(schema["oneOf"]):
            try:
                validate(value, sub, f"{path}.oneOf[{idx}]")
                matches += 1
            except ValidationError:
                pass
        if matches != 1:
            raise ValidationError(f"{path}: matched {matches} of oneOf (need exactly 1)")

    if "anyOf" in schema:
        ok = False
        for idx, sub in enumerate(schema["anyOf"]):
            try:
                validate(value, sub, f"{path}.anyOf[{idx}]")
                ok = True
                break
            except ValidationError:
                pass
        if not ok:
            raise ValidationError(f"{path}: matched none of anyOf")

    type_name = schema.get("type")
    if type_name and not _type_ok(value, type_name):
        raise ValidationError(f"{path}: expected {type_name}, got {type(value).__name__}")

    if type_name == "object":
        required: List[str] = schema.get("required", [])
        missing = [k for k in required if k not in value]
        if missing:
            raise ValidationError(f"{path}: missing required keys {missing}")
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in value:
                validate(value[key], sub, f"{path}.{key}")
        # additionalProperties: false rejects unknown keys; a schema validates them.
        ap = schema.get("additionalProperties")
        if ap is not None:
            extras = [k for k in value if k not in props]
            if ap is False and extras:
                raise ValidationError(f"{path}: unexpected keys {extras}")
            if isinstance(ap, dict):
                for k in extras:
                    validate(value[k], ap, f"{path}.{k}")
        if "minProperties" in schema and len(value) < schema["minProperties"]:
            raise ValidationError(f"{path}: needs >= {schema['minProperties']} properties")
        if "maxProperties" in schema and len(value) > schema["maxProperties"]:
            raise ValidationError(f"{path}: needs <= {schema['maxProperties']} properties")

    if type_name == "array":
        items = schema.get("items")
        if items is not None:
            for idx, item in enumerate(value):
                validate(item, items, f"{path}[{idx}]")
        if "minItems" in schema and len(value) < schema["minItems"]:
            raise ValidationError(f"{path}: needs >= {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            raise ValidationError(f"{path}: needs <= {schema['maxItems']} items")

    if "minimum" in schema and _is_number(value) and value < schema["minimum"]:
        raise ValidationError(f"{path}: {value} below minimum {schema['minimum']}")
    if "maximum" in schema and _is_number(value) and value > schema["maximum"]:
        raise ValidationError(f"{path}: {value} above maximum {schema['maximum']}")
    if "minLength" in schema and isinstance(value, str) and len(value) < schema["minLength"]:
        raise ValidationError(f"{path}: string shorter than {schema['minLength']}")
    if "maxLength" in schema and isinstance(value, str) and len(value) > schema["maxLength"]:
        raise ValidationError(f"{path}: string longer than {schema['maxLength']}")


class SkillConfigSchema:
    """Validates the shape of the skill's runtime configuration object."""

    SCHEMA: Dict[str, Any] = {
        "type": "object",
        "required": ["environment", "log_level", "llm", "flags"],
        "properties": {
            "environment": {"type": "string", "enum": ["development", "staging", "production"]},
            "log_level": {"type": "string", "enum": ["DEBUG", "INFO", "WARNING", "ERROR"]},
            "llm": {
                "type": "object",
                "required": ["provider", "model", "temperature"],
                "properties": {
                    "provider": {"type": "string", "minLength": 1},
                    "model": {"type": "string", "minLength": 1},
                    "temperature": {"type": "number", "minimum": 0, "maximum": 2},
                },
            },
            "flags": {"type": "object"},
        },
    }

    @classmethod
    def validate(cls, settings_dict: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        try:
            validate(settings_dict, cls.SCHEMA)
            return True, None
        except ValidationError as exc:
            return False, str(exc)
