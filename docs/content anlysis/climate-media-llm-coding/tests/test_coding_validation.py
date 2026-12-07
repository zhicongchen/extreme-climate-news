"""Synthetic-only tests for LLM coding-output validation.

Every document here is hand-built; none is generated from real news articles
and no API is called. The schema under test is ``schemas/coding_output.schema.json``.
"""

from __future__ import annotations

import json

import pytest
from jsonschema import Draft202012Validator

from climate_media.coding_validation import (
    SCHEMA_PATH,
    CodingValidationReport,
    FindingCode,
    load_schema_info,
    preserved_codes,
    validate_coding_output,
    validate_coding_outputs,
)


def make_document(**overrides):
    """A fully-valid coding result, with ``overrides`` applied on top."""
    doc = {
        "global_id": "INC-0001",
        "codes": {
            "weather_event": ["Flooding", "Storm Surge"],
            "issue_frame": ["Environmental", "Public safety"],
            "climate_change_linkage": "General linkage",
            "political_actor_mentions": 3,
            "policy_document_mentions": 1,
            "news_sources": ["Government", "News Media"],
            "affected_groups": ["General public"],
            "impact_domains": ["Infrastructure", "Economic"],
            "risk_severity": "Severe",
            "response_type": ["Early warning", "Emergency Response"],
            "response_efficacy": "Positive",
            "news_tone": "Negative",
        },
        "uncertainty_flags": [],
    }
    for key, value in overrides.items():
        if key in ("codes", "uncertainty_flags"):
            doc[key] = value
        else:
            doc[key] = value
    return doc


# ---------------------------------------------------------------------------
# Schema sanity
# ---------------------------------------------------------------------------


def test_schema_is_valid_json_and_json_schema():
    raw = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert raw["type"] == "object"
    # The schema itself must be a valid JSON Schema.
    Draft202012Validator.check_schema(raw)


def test_schema_derives_variable_roles_from_schema():
    info = load_schema_info()
    assert info.multi_response == [
        "weather_event",
        "issue_frame",
        "news_sources",
        "affected_groups",
        "impact_domains",
        "response_type",
    ]
    assert info.single_response == [
        "climate_change_linkage",
        "risk_severity",
        "response_efficacy",
        "news_tone",
    ]
    assert info.count == ["political_actor_mentions", "policy_document_mentions"]
    # Uncertainty categories come from the schema enums, not hard-coded logic.
    assert info.has_unclear["weather_event"] is True
    assert info.has_unclear["news_sources"] is False
    assert info.has_unclear["news_tone"] is False
    assert info.has_unclear["political_actor_mentions"] is False


# ---------------------------------------------------------------------------
# Valid document
# ---------------------------------------------------------------------------


def test_fully_valid_document_passes():
    result = validate_coding_output(make_document(), expected_global_id="INC-0001")
    assert result.is_valid
    assert result.findings == []


def test_valid_document_with_unclear_flagged_passes():
    doc = make_document(
        codes={
            **make_document()["codes"],
            "risk_severity": "Unclear",
        },
        uncertainty_flags=["risk_severity"],
    )
    result = validate_coding_output(doc, expected_global_id="INC-0001")
    assert result.is_valid
    assert result.findings == []


def test_valid_document_with_null_flagged_passes():
    doc = make_document(
        codes={**make_document()["codes"], "news_tone": None},
        uncertainty_flags=["news_tone"],
    )
    assert validate_coding_output(doc).is_valid


# ---------------------------------------------------------------------------
# 1. Invalid category labels or data types
# ---------------------------------------------------------------------------


def test_invalid_category_label_is_rejected_and_preserved():
    doc = make_document(
        codes={**make_document()["codes"], "weather_event": ["Flooding", "Tornado"]}
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    codes = [f.code for f in result.findings]
    assert FindingCode.INVALID_CATEGORY_OR_TYPE in codes
    # The valid category is preserved; the invalid one is dropped.
    assert result.preserved["weather_event"] == ["Flooding"]


def test_invalid_single_response_type_is_rejected():
    doc = make_document(codes={**make_document()["codes"], "news_tone": 123})
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(
        f.code is FindingCode.INVALID_CATEGORY_OR_TYPE for f in result.findings
    )


def test_unknown_property_is_rejected():
    doc = make_document(codes={**make_document()["codes"], "made_up_var": "x"})
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(
        f.code is FindingCode.INVALID_CATEGORY_OR_TYPE for f in result.findings
    )


def test_missing_required_variable_is_rejected():
    codes = make_document()["codes"]
    del codes["news_tone"]
    result = validate_coding_output(make_document(codes=codes))
    assert not result.is_valid
    assert any(
        f.code is FindingCode.INVALID_CATEGORY_OR_TYPE for f in result.findings
    )


# ---------------------------------------------------------------------------
# 2. Negative count values
# ---------------------------------------------------------------------------


def test_negative_count_is_rejected():
    doc = make_document(
        codes={**make_document()["codes"], "political_actor_mentions": -1}
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    finding = next(f for f in result.findings if f.code is FindingCode.NEGATIVE_COUNT)
    assert finding.variable == "political_actor_mentions"


def test_float_count_is_rejected_as_not_integer():
    # 2.0 passes JSON Schema's "integer" type (zero fractional part) but is not
    # a genuine integer; the QC check must catch it.
    doc = make_document(
        codes={**make_document()["codes"], "policy_document_mentions": 2.0}
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(f.code is FindingCode.COUNT_NOT_INTEGER for f in result.findings)


def test_zero_and_positive_counts_are_valid():
    doc = make_document(
        codes={
            **make_document()["codes"],
            "political_actor_mentions": 0,
            "policy_document_mentions": 5,
        }
    )
    assert validate_coding_output(doc).is_valid


# ---------------------------------------------------------------------------
# 3. Duplicate categories in multiple-response variables
# ---------------------------------------------------------------------------


def test_duplicate_categories_are_rejected():
    doc = make_document(
        codes={**make_document()["codes"], "issue_frame": ["Economic", "Economic"]}
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(f.code is FindingCode.DUPLICATE_CATEGORIES for f in result.findings)


def test_no_duplicates_in_distinct_categories():
    doc = make_document(
        codes={**make_document()["codes"], "issue_frame": ["Economic", "Morality"]}
    )
    assert validate_coding_output(doc).is_valid


# ---------------------------------------------------------------------------
# 4. Mutually exclusive categories (General Extreme Weather)
# ---------------------------------------------------------------------------


def test_general_extreme_weather_excludes_specific_categories():
    doc = make_document(
        codes={
            **make_document()["codes"],
            "weather_event": ["General Extreme Weather", "Flooding"],
        }
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    finding = next(
        f for f in result.findings if f.code is FindingCode.MUTUALLY_EXCLUSIVE_CATEGORIES
    )
    assert finding.variable == "weather_event"


def test_general_extreme_weather_alone_is_valid():
    doc = make_document(
        codes={**make_document()["codes"], "weather_event": ["General Extreme Weather"]}
    )
    assert validate_coding_output(doc).is_valid


def test_general_extreme_weather_with_other_or_unclear_is_not_specific():
    # "Other" and "Unclear" are not specific weather event categories, so they
    # are not covered by the exclusivity rule.
    doc = make_document(
        codes={
            **make_document()["codes"],
            "weather_event": ["General Extreme Weather", "Other"],
        }
    )
    result = validate_coding_output(doc)
    assert not any(
        f.code is FindingCode.MUTUALLY_EXCLUSIVE_CATEGORIES for f in result.findings
    )


# ---------------------------------------------------------------------------
# 5. Missing uncertainty flags for "Unclear" / null results
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "variable,value",
    [
        ("risk_severity", "Unclear"),  # single-response "Unclear"
        ("news_tone", None),  # single-response null (no "Unclear" category)
        ("political_actor_mentions", None),  # count null
    ],
)
def test_missing_flag_for_unclear_or_null_is_rejected(variable, value):
    doc = make_document(
        codes={**make_document()["codes"], variable: value},
        uncertainty_flags=[],
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    finding = next(
        f for f in result.findings if f.code is FindingCode.MISSING_UNCERTAINTY_FLAG
    )
    assert finding.variable == variable


def test_missing_flag_for_unclear_multi_response_is_rejected():
    doc = make_document(
        codes={**make_document()["codes"], "weather_event": ["Unclear"]},
        uncertainty_flags=[],
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(
        f.code is FindingCode.MISSING_UNCERTAINTY_FLAG for f in result.findings
    )


def test_absence_category_does_not_require_a_flag():
    # "Not Evaluated" is a non-applicability category, not an uncertainty
    # signal, so it must not be forced into uncertainty_flags.
    doc = make_document(
        codes={**make_document()["codes"], "risk_severity": "Not Evaluated"},
        uncertainty_flags=[],
    )
    assert validate_coding_output(doc).is_valid


def test_zero_count_does_not_require_a_flag():
    doc = make_document(
        codes={**make_document()["codes"], "political_actor_mentions": 0},
        uncertainty_flags=[],
    )
    assert validate_coding_output(doc).is_valid


# ---------------------------------------------------------------------------
# 6. Mismatched global_id
# ---------------------------------------------------------------------------


def test_global_id_mismatch_is_rejected():
    result = validate_coding_output(
        make_document(), expected_global_id="INC-0002"
    )
    assert not result.is_valid
    finding = next(
        f for f in result.findings if f.code is FindingCode.GLOBAL_ID_MISMATCH
    )
    assert finding.path == "global_id"


def test_global_id_match_when_expected_provided():
    assert validate_coding_output(
        make_document(), expected_global_id="INC-0001"
    ).is_valid


def test_global_id_not_checked_when_not_provided():
    assert validate_coding_output(make_document()).is_valid


# ---------------------------------------------------------------------------
# Bonus QC: duplicate / unknown uncertainty flags
# ---------------------------------------------------------------------------


def test_duplicate_uncertainty_flags_are_rejected():
    doc = make_document(uncertainty_flags=["risk_severity", "risk_severity"])
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(
        f.code is FindingCode.DUPLICATE_UNCERTAINTY_FLAG for f in result.findings
    )


def test_unknown_uncertainty_flag_is_rejected_by_schema():
    doc = make_document(uncertainty_flags=["not_a_variable"])
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert any(
        f.code is FindingCode.INVALID_CATEGORY_OR_TYPE for f in result.findings
    )


# ---------------------------------------------------------------------------
# Preservation of valid results
# ---------------------------------------------------------------------------


def test_preserved_keeps_valid_categories_in_partial_multi_response():
    doc = make_document(
        codes={
            **make_document()["codes"],
            "impact_domains": ["Health", "Nonsense", "Economic"],
        }
    )
    result = validate_coding_output(doc)
    assert not result.is_valid
    assert result.preserved["impact_domains"] == ["Health", "Economic"]


def test_preserved_none_for_missing_codes():
    assert preserved_codes({"global_id": "INC-0001"}) is None


def test_preserved_keeps_valid_counts_and_drops_invalid():
    doc = make_document(
        codes={
            **make_document()["codes"],
            "political_actor_mentions": -3,
            "policy_document_mentions": 4,
        }
    )
    preserved = preserved_codes(doc)
    assert preserved["political_actor_mentions"] is None
    assert preserved["policy_document_mentions"] == 4


# ---------------------------------------------------------------------------
# Batch validation
# ---------------------------------------------------------------------------


def test_batch_validation_reports_totals():
    good = make_document()
    bad = make_document(codes={**make_document()["codes"], "news_tone": 123})
    report = validate_coding_outputs(
        [good, bad], expected_global_ids=["INC-0001", "INC-0001"]
    )
    assert isinstance(report, CodingValidationReport)
    assert report.total == 2
    assert report.n_valid == 1
    assert report.n_invalid == 1


def test_validate_non_dict_document_is_rejected():
    result = validate_coding_output(["not", "an", "object"])
    assert not result.is_valid
    assert result.preserved is None
