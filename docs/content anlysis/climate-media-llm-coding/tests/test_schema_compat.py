"""OpenAI Structured Outputs (``strict: true``) compatibility checks.

These tests encode the *documented* requirements from the current Structured
Outputs guide (https://developers.openai.com/api/docs/guides/structured-outputs)
so a future edit to the schema fails loudly if it drifts out of the supported
subset. They never call the API — they only inspect ``schemas/coding_output.schema.json``.
"""

from __future__ import annotations

import json
from typing import Any

from jsonschema import Draft202012Validator

from climate_media.coding_validation import SCHEMA_PATH


def _schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _walk(node: Any):
    """Yield every mapping node in the schema (objects and their children)."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _all_keys(schema: dict[str, Any]) -> set[str]:
    """Collect only JSON Schema *keywords* (not property names) in the schema."""
    keys: set[str] = set()

    def collect(node: Any) -> None:
        if not isinstance(node, dict):
            return
        keys.update(node.keys())
        # Recurse into subschema values, not into property-name mappings.
        for subschema in node.get("properties", {}).values():
            collect(subschema)
        for subschema in node.get("$defs", {}).values():
            collect(subschema)
        if isinstance(node.get("items"), dict):
            collect(node["items"])
        for keyword in ("anyOf", "oneOf", "allOf"):
            for subschema in node.get(keyword, []):
                collect(subschema)

    collect(schema)
    return keys


# ---------------------------------------------------------------------------
# Documented structural requirements
# ---------------------------------------------------------------------------


def test_root_is_an_object_and_not_anyof():
    schema = _schema()
    assert schema["type"] == "object"
    assert "anyOf" not in schema


def test_every_object_disallows_extra_properties():
    schema = _schema()
    for node in _walk(schema):
        if node.get("type") == "object" or (
            isinstance(node.get("type"), list) and "object" in node["type"]
        ):
            assert node.get("additionalProperties") is False, (
                f"object must set additionalProperties: false: {node}"
            )


def test_every_object_requires_all_declared_properties():
    schema = _schema()
    for node in _walk(schema):
        if "properties" not in node:
            continue
        declared = set(node["properties"].keys())
        required = set(node.get("required", []))
        assert declared == required, (
            "every declared property must be required (and vice versa): "
            f"declared={sorted(declared)} required={sorted(required)}"
        )


def test_schema_uses_only_documented_supported_keywords():
    # Whitelist of keywords that appear in the documented supported subset
    # (type, properties, items, required, additionalProperties, enum) plus the
    # inert ``description`` metadata shown in the guide's own examples.
    allowed = {
        "type",
        "properties",
        "items",
        "required",
        "additionalProperties",
        "enum",
        "description",
    }
    unsupported = _all_keys(_schema()) - allowed
    assert not unsupported, f"unsupported/undocumented keywords found: {unsupported}"


# ---------------------------------------------------------------------------
# Nullable / optional semantics
# ---------------------------------------------------------------------------


def test_null_semantics_use_nullable_type_unions_not_sentinels():
    schema = _schema()
    props = schema["properties"]["codes"]["properties"]
    nullable_fields = [
        "climate_change_linkage",
        "risk_severity",
        "response_efficacy",
        "news_tone",
        "political_actor_mentions",
        "policy_document_mentions",
        "weather_event",
        "issue_frame",
        "news_sources",
        "affected_groups",
        "impact_domains",
        "response_type",
    ]
    for name in nullable_fields:
        types = props[name]["type"]
        assert isinstance(types, list) and "null" in types, (
            f"{name} must permit null via a type union, not a sentinel label"
        )


def test_null_values_validate_against_the_approved_schema():
    # The Python validator must accept ``null`` for every nullable field (the
    # schema permits null via type unions) and report no schema type error.
    from climate_media.coding_validation import FindingCode, validate_coding_output

    doc = {
        "global_id": "INC-0001",
        "codes": {
            "weather_event": ["Flooding"],
            "issue_frame": ["Public safety"],
            "climate_change_linkage": None,
            "political_actor_mentions": None,
            "policy_document_mentions": 0,
            "news_sources": ["Government"],
            "affected_groups": ["General public"],
            "impact_domains": ["Infrastructure"],
            "risk_severity": None,
            "response_type": ["Early warning"],
            "response_efficacy": None,
            "news_tone": None,
        },
        "uncertainty_flags": [
            "climate_change_linkage",
            "political_actor_mentions",
            "risk_severity",
            "response_efficacy",
            "news_tone",
        ],
    }
    result = validate_coding_output(doc)
    assert not any(
        f.code is FindingCode.INVALID_CATEGORY_OR_TYPE for f in result.findings
    ), result.findings
    assert result.is_valid


def test_schema_is_valid_json_schema():
    Draft202012Validator.check_schema(_schema())
