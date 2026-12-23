"""Validation of LLM coding output against the researcher-approved JSON Schema.

This module is the *only* consumer of ``schemas/coding_output.schema.json``.
It loads the schema once and derives every coding rule it needs from that file
(variable names, permitted categories, response cardinality, uncertainty
categories), so the schema remains the single source of truth. It never
modifies the schema, the codebook, or the prompt files.

Two layers of checking are applied to each coding result document:

1. **Schema validation** (JSON Schema 2020-12) catches invalid types, unknown
   properties, missing required fields, and out-of-enum category labels.
2. **Quality-control checks** catch defects the schema deliberately cannot
   express: negative counts, non-integer counts, duplicate categories in
   multiple-response variables, the codebook's ``General Extreme Weather``
   exclusivity rule, missing uncertainty flags for ``"Unclear"``/``null``
   results, and mismatched ``global_id`` values.

A ``preserved`` view of each document keeps the individually-valid coding
results (for example, the valid categories inside a multiple-response array),
so valid work is never discarded because of a single bad item elsewhere.
"""

from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from jsonschema import Draft202012Validator
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Schema location and metadata derivation
# ---------------------------------------------------------------------------

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "coding_output.schema.json"

# Names of the codebook's 12 coding variables, in schema order.
_VARIABLE_NAMES = [
    "weather_event",
    "issue_frame",
    "climate_change_linkage",
    "political_actor_mentions",
    "policy_document_mentions",
    "news_sources",
    "affected_groups",
    "impact_domains",
    "risk_severity",
    "response_type",
    "response_efficacy",
    "news_tone",
]

# Weather-event categories against which ``General Extreme Weather`` is
# mutually exclusive, per the codebook: "General Extreme Weather is mutually
# exclusive with all specific weather event categories." ``Other`` (an
# unlisted category) and ``Unclear`` (an uncertainty category) are not
# "specific weather event categories", so they are intentionally excluded.
_WEATHER_SPECIFIC_CATEGORIES = [
    "Tropical Cyclone",
    "Heavy Rainfall",
    "Extreme Heat",
    "Extreme Cold",
    "Severe Convective Weather",
    "Drought",
    "Flooding",
    "Storm Surge",
]

GENERAL_WEATHER = "General Extreme Weather"
UNCLEAR = "Unclear"


def _load_schema() -> dict[str, Any]:
    """Load and return the researcher-approved schema (read-only)."""
    with SCHEMA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


class _SchemaInfo(BaseModel):
    """Metadata derived once from the schema at import time."""

    raw_schema: dict[str, Any]
    variable_names: list[str]
    multi_response: list[str]
    single_response: list[str]
    count: list[str]
    permitted: dict[str, list[str]]
    has_unclear: dict[str, bool]


def _derive_schema_info(schema: dict[str, Any]) -> _SchemaInfo:
    props = schema["properties"]["codes"]["properties"]

    multi: list[str] = []
    single: list[str] = []
    count: list[str] = []
    permitted: dict[str, list[str]] = {}
    has_unclear: dict[str, bool] = {}

    for name in _VARIABLE_NAMES:
        spec = props[name]
        types = spec.get("type")
        type_set = set(types if isinstance(types, list) else [types])
        if "array" in type_set:
            multi.append(name)
        elif "integer" in type_set:
            count.append(name)
        else:
            single.append(name)

        if "enum" in spec:
            labels = [v for v in spec["enum"] if v is not None]
            permitted[name] = labels
            has_unclear[name] = UNCLEAR in labels
        else:
            # Array variables carry their enum on ``items``; count variables
            # have no enum at all.
            items = spec.get("items") or {}
            labels = [v for v in items.get("enum", []) if v is not None]
            permitted[name] = labels
            has_unclear[name] = UNCLEAR in labels

    return _SchemaInfo(
        raw_schema=schema,
        variable_names=list(_VARIABLE_NAMES),
        multi_response=multi,
        single_response=single,
        count=count,
        permitted=permitted,
        has_unclear=has_unclear,
    )


_INFO = _derive_schema_info(_load_schema())
_VALIDATOR = Draft202012Validator(_INFO.raw_schema)

# ---------------------------------------------------------------------------
# Report types
# ---------------------------------------------------------------------------


class FindingSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


class FindingCode(str, Enum):
    INVALID_CATEGORY_OR_TYPE = "invalid_category_or_type"
    NEGATIVE_COUNT = "negative_count"
    COUNT_NOT_INTEGER = "count_not_integer"
    DUPLICATE_CATEGORIES = "duplicate_categories"
    MUTUALLY_EXCLUSIVE_CATEGORIES = "mutually_exclusive_categories"
    MISSING_UNCERTAINTY_FLAG = "missing_uncertainty_flag"
    DUPLICATE_UNCERTAINTY_FLAG = "duplicate_uncertainty_flag"
    GLOBAL_ID_MISMATCH = "global_id_mismatch"


class CodingFinding(BaseModel):
    code: FindingCode
    severity: FindingSeverity
    variable: Optional[str] = None
    message: str
    path: str = ""


class CodingResult(BaseModel):
    """Per-document validation outcome."""

    global_id: Optional[str] = None
    is_valid: bool
    findings: list[CodingFinding] = Field(default_factory=list)
    preserved: Optional[dict[str, Any]] = None

    @property
    def errors(self) -> list[CodingFinding]:
        return [f for f in self.findings if f.severity is FindingSeverity.ERROR]


class CodingValidationReport(BaseModel):
    """Batch validation outcome."""

    total: int
    results: list[CodingResult] = Field(default_factory=list)

    @property
    def n_valid(self) -> int:
        return sum(1 for r in self.results if r.is_valid)

    @property
    def n_invalid(self) -> int:
        return self.total - self.n_valid


# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------


def _schema_findings(document: dict[str, Any]) -> list[CodingFinding]:
    """Translate JSON Schema violations into coding findings."""
    findings: list[CodingFinding] = []
    for err in _VALIDATOR.iter_errors(document):
        # Path is deques of the offending location; keep the innermost token.
        path_tokens = [str(t) for t in err.absolute_path]
        variable = path_tokens[0] if path_tokens else None
        findings.append(
            CodingFinding(
                code=FindingCode.INVALID_CATEGORY_OR_TYPE,
                severity=FindingSeverity.ERROR,
                variable=variable if variable in _VARIABLE_NAMES else None,
                message=err.message,
                path="/".join(path_tokens),
            )
        )
    return findings


# ---------------------------------------------------------------------------
# Quality-control checks
# ---------------------------------------------------------------------------


def _qc_findings(
    document: dict[str, Any], expected_global_id: Optional[str]
) -> list[CodingFinding]:
    findings: list[CodingFinding] = []

    global_id = document.get("global_id")
    if expected_global_id is not None and global_id != expected_global_id:
        findings.append(
            CodingFinding(
                code=FindingCode.GLOBAL_ID_MISMATCH,
                severity=FindingSeverity.ERROR,
                message=(
                    f"global_id {global_id!r} does not match the expected "
                    f"article identifier {expected_global_id!r}."
                ),
                path="global_id",
            )
        )

    codes = document.get("codes")
    if not isinstance(codes, dict):
        return findings

    uncertainty_flags = document.get("uncertainty_flags")
    flags = list(uncertainty_flags) if isinstance(uncertainty_flags, list) else []

    # 1. Count variables: non-negativity and integer type.
    for name in _INFO.count:
        value = codes.get(name)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int):
            # Only floats need an explicit finding here: JSON Schema treats
            # ``2.0`` as an "integer" (zero fractional part), but a float is
            # not a genuine integer type. Other non-integer types (bool, str,
            # list) are already reported by schema validation.
            if isinstance(value, float):
                findings.append(
                    CodingFinding(
                        code=FindingCode.COUNT_NOT_INTEGER,
                        severity=FindingSeverity.ERROR,
                        variable=name,
                        message=(
                            f"{name} must be a non-negative integer, got a "
                            f"float {value!r}."
                        ),
                        path=f"codes.{name}",
                    )
                )
            continue
        if value < 0:
            findings.append(
                CodingFinding(
                    code=FindingCode.NEGATIVE_COUNT,
                    severity=FindingSeverity.ERROR,
                    variable=name,
                    message=f"{name} must be non-negative, got {value}.",
                    path=f"codes.{name}",
                )
            )

    # 2. Multiple-response variables: no duplicate categories.
    for name in _INFO.multi_response:
        value = codes.get(name)
        if not isinstance(value, list):
            continue
        seen: set[str] = set()
        dupes: list[str] = []
        for item in value:
            if item in seen and item not in dupes:
                dupes.append(item)
            seen.add(item)
        if dupes:
            findings.append(
                CodingFinding(
                    code=FindingCode.DUPLICATE_CATEGORIES,
                    severity=FindingSeverity.ERROR,
                    variable=name,
                    message=f"{name} lists duplicate categories: {', '.join(repr(d) for d in dupes)}.",
                    path=f"codes.{name}",
                )
            )

    # 3. Mutually exclusive categories (codebook: "General Extreme Weather").
    weather = codes.get("weather_event")
    if isinstance(weather, list) and GENERAL_WEATHER in weather:
        conflicting = [c for c in weather if c in _WEATHER_SPECIFIC_CATEGORIES]
        if conflicting:
            findings.append(
                CodingFinding(
                    code=FindingCode.MUTUALLY_EXCLUSIVE_CATEGORIES,
                    severity=FindingSeverity.ERROR,
                    variable="weather_event",
                    message=(
                        f"{GENERAL_WEATHER!r} is mutually exclusive with the "
                        f"specific weather event categories {', '.join(repr(c) for c in conflicting)}."
                    ),
                    path="codes.weather_event",
                )
            )

    # 4. Missing uncertainty flags for "Unclear" / null results.
    flag_set = set(flags)
    for name in _VARIABLE_NAMES:
        value = codes.get(name)
        signals_uncertainty = _signals_uncertainty(name, value)
        if signals_uncertainty and name not in flag_set:
            findings.append(
                CodingFinding(
                    code=FindingCode.MISSING_UNCERTAINTY_FLAG,
                    severity=FindingSeverity.ERROR,
                    variable=name,
                    message=(
                        f"{name} result {value!r} indicates unresolved "
                        f"uncertainty but {name!r} is missing from uncertainty_flags."
                    ),
                    path=f"codes.{name}",
                )
            )

    # 5. Duplicate entries in uncertainty_flags ("list each variable at most once").
    flag_seen: set[str] = set()
    flag_dupes: list[str] = []
    for f in flags:
        if not isinstance(f, str):
            continue
        if f in flag_seen and f not in flag_dupes:
            flag_dupes.append(f)
        flag_seen.add(f)
    if flag_dupes:
        findings.append(
            CodingFinding(
                code=FindingCode.DUPLICATE_UNCERTAINTY_FLAG,
                severity=FindingSeverity.ERROR,
                message=(
                    "uncertainty_flags lists duplicate variables: "
                    f"{', '.join(repr(d) for d in flag_dupes)}."
                ),
                path="uncertainty_flags",
            )
        )

    return findings


def _signals_uncertainty(name: str, value: Any) -> bool:
    """Whether a coding result signals unresolved uncertainty.

    Mirrors the Output Instructions: a variable must be flagged when its result
    is ``"Unclear"``, ``["Unclear"]`` (or an array containing ``"Unclear"``),
    or ``null``. Absence/non-applicability categories (e.g. ``Not Evaluated``,
    ``No response discussed``, count ``0``) do *not* signal uncertainty.
    """
    if value is None:
        return True
    if name in _INFO.multi_response and isinstance(value, list):
        return UNCLEAR in value
    if name in _INFO.single_response and value == UNCLEAR:
        return True
    return False


# ---------------------------------------------------------------------------
# Preservation of valid results
# ---------------------------------------------------------------------------


def preserved_codes(document: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Return a copy of ``codes`` retaining only individually-valid results.

    Multiple-response arrays keep their valid category labels and drop invalid
    ones; single-response and count values are kept only when individually
    valid (otherwise set to ``None``). Returns ``None`` when ``codes`` is not a
    mapping. This salvage view is independent of the document's overall
    validity: it never invents values, only filters out the invalid ones.
    """
    codes = document.get("codes")
    if not isinstance(codes, dict):
        return None

    kept: dict[str, Any] = {}
    for name in _VARIABLE_NAMES:
        value = codes.get(name)
        if name in _INFO.multi_response:
            if isinstance(value, list):
                valid = [v for v in value if v in _INFO.permitted[name]]
                kept[name] = valid
            else:
                kept[name] = None
        elif name in _INFO.count:
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                kept[name] = value
            else:
                kept[name] = None
        else:  # single response
            if value in _INFO.permitted[name]:
                kept[name] = value
            else:
                kept[name] = None
    return kept


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def validate_coding_output(
    document: dict[str, Any], *, expected_global_id: Optional[str] = None
) -> CodingResult:
    """Validate a single coding-result document.

    ``document`` must be the already-decoded JSON object produced by the
    coding model. ``expected_global_id`` is the article identifier the request
    supplied; when provided, a mismatch is reported as an error (the schema
    itself only guarantees the value is a string, so the application verifies
    the match independently).
    """
    if not isinstance(document, dict):
        return CodingResult(
            global_id=None,
            is_valid=False,
            findings=[
                CodingFinding(
                    code=FindingCode.INVALID_CATEGORY_OR_TYPE,
                    severity=FindingSeverity.ERROR,
                    message="coding output must be a JSON object, not a list/scalar.",
                    path="$",
                )
            ],
            preserved=None,
        )

    findings = _schema_findings(document) + _qc_findings(document, expected_global_id)
    errors = [f for f in findings if f.severity is FindingSeverity.ERROR]

    return CodingResult(
        global_id=document.get("global_id"),
        is_valid=not errors,
        findings=findings,
        preserved=preserved_codes(document),
    )


def validate_coding_outputs(
    documents: list[dict[str, Any]],
    *,
    expected_global_ids: Optional[list[Optional[str]]] = None,
) -> CodingValidationReport:
    """Validate a batch of coding-result documents.

    ``expected_global_ids``, when given, must have the same length as
    ``documents`` and supplies the expected ``global_id`` for each document.
    """
    ids = expected_global_ids or [None] * len(documents)
    results = [
        validate_coding_output(doc, expected_global_id=ids[i])
        for i, doc in enumerate(documents)
    ]
    return CodingValidationReport(total=len(documents), results=results)


def load_schema_info() -> _SchemaInfo:
    """Expose the derived schema metadata (variable roles, permitted labels)."""
    return _INFO
