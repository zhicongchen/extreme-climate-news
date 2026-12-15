"""Post-hoc quality checks on one LLM output (rules the JSON schema cannot express).

Errors follow climate-media-llm-coding's coding_validation.py (re-implemented
here, not imported): schema violations, negative or non-integer counts,
duplicate categories, General Extreme Weather exclusivity, "Unclear"/null
results missing from uncertainty_flags, duplicate flags, id mismatch (only
when the user message shows the article id).
Additions in this workflow: empty arrays (error); absence categories and
"Unclear" standing alone (codebook.yaml `exclusive_with: all`) and
cross-variable consistency rules (warnings).
"""

from __future__ import annotations

import re
from typing import Any, Iterator, Optional

from jsonschema import Draft202012Validator

from .derive import all_codes, derive
from .prompt import build_schema
from .task import Task

_VALIDATORS: dict[int, Draft202012Validator] = {}


def _validator(task: Task) -> Draft202012Validator:
    key = id(task)
    if key not in _VALIDATORS:
        _VALIDATORS[key] = Draft202012Validator(build_schema(task))
    return _VALIDATORS[key]


def _f(severity: str, check: str, message: str, variable: Optional[str] = None) -> dict:
    return {"severity": severity, "check": check, "variable": variable, "message": message}


def _matches(value: Any, cond: dict) -> bool:
    if "equals" in cond:
        want = cond["equals"]
        if isinstance(want, list) and isinstance(value, list):
            return sorted(value) == sorted(want)
        return value == want
    if "in" in cond:
        if isinstance(value, list):
            return any(x in cond["in"] for x in value)
        return value in cond["in"]
    return False


def _strings_at(obj: Any, path: list[str], prefix: str = "") -> Iterator[tuple[str, str]]:
    """Yield (location, string) for a dotted path where "*" matches any key."""
    if not path:
        if isinstance(obj, str):
            yield prefix, obj
        return
    head, rest = path[0], path[1:]
    if isinstance(obj, dict):
        keys = obj.keys() if head == "*" else [head] if head in obj else []
        for k in keys:
            yield from _strings_at(obj[k], rest, f"{prefix}.{k}" if prefix else k)


_SPLIT = re.compile(r"…+|\.{3,}")
_STRIP = "\"'“”‘’「」『』《》〈〉()（）[]【】,，.。;；:：!！?？ "


def _squash(s: str) -> str:
    return "".join(s.split())


def check_evidence(task: Task, output: dict, article_text: str) -> list[dict]:
    """Each excerpt (segments split at an ellipsis) must occur verbatim in headline + text."""
    findings = []
    hay = _squash(article_text)
    for path in task.evidence_fields:
        for loc, text in _strings_at(output, path.split(".")):
            for seg in _SPLIT.split(text):
                seg = _squash(seg).strip(_STRIP)
                if len(seg) >= 4 and seg not in hay:
                    findings.append(_f("warning", "evidence_not_verbatim", f"excerpt not found in the article: {seg[:60]!r}", loc))
    return findings


def check_output(task: Task, output: dict, expected_id: Optional[str] = None,
                 article_text: Optional[str] = None) -> list[dict]:
    findings: list[dict] = []

    # 1. JSON schema (types, enums, required fields)
    for err in _validator(task).iter_errors(output):
        path = "/".join(str(p) for p in err.absolute_path)
        findings.append(_f("error", "schema", f"{path}: {err.message}"))

    idf = task.id_field
    # only meaningful when the prompt shows the id (screening v1 does not)
    if expected_id is not None and task.id_in_prompt and str(output.get(idf)) != str(expected_id):
        findings.append(_f("error", "id_mismatch", f"{idf} {output.get(idf)!r} != expected {expected_id!r} (the input id is kept)"))

    codes = all_codes(task, output)          # model codes + derived variables (codes/derive.py)
    flags = output.get("uncertainty_flags") or []

    for v in task.variables:
        val = codes.get(v.id)

        # 2. multi-response: duplicates and mutual exclusivity
        if v.type == "multi" and isinstance(val, list):
            if len(val) != len(set(val)):
                findings.append(_f("error", "duplicate_category", f"duplicate labels {val}", v.id))
            if len(val) == 0:
                findings.append(_f("error", "empty_array", "empty array; use an absence/Unclear category or null", v.id))
            for c in v.categories:
                if c.label not in val or not c.exclusive_with:
                    continue
                others = [x for x in val if x != c.label]
                if c.exclusive_with != "all":
                    others = [x for x in others if x in c.exclusive_with]
                if others:
                    # explicit codebook rule (e.g. General Extreme Weather) -> error;
                    # "must stand alone" for absence/Unclear labels is this workflow's addition -> warning
                    sev = "warning" if c.exclusive_with == "all" else "error"
                    findings.append(_f(sev, "exclusive_category", f"{c.label!r} cannot be combined with {others}", v.id))

        # 3. counts must be non-negative integers (2.0 passes the schema but is not an int)
        if v.type == "count" and isinstance(val, float):
            findings.append(_f("error", "count_not_integer", f"count must be an integer, got {val!r}", v.id))
        if v.type == "count" and isinstance(val, (int, float)) and not isinstance(val, bool) and val < 0:
            findings.append(_f("error", "negative_count", f"negative count {val}", v.id))

        # 4. Unclear / null must be flagged
        if task.include_uncertainty_flags and v.type != "text":
            unc = val is None or (v.uncertainty and (val == v.uncertainty or (isinstance(val, list) and v.uncertainty in val)))
            if unc and v.id not in flags:
                findings.append(_f("error", "missing_uncertainty_flag", f"result {val!r} is not listed in uncertainty_flags", v.id))

    if task.include_uncertainty_flags and len(flags) != len(set(flags)):
        findings.append(_f("error", "duplicate_flag", f"duplicate uncertainty flags {flags}"))

    # 5. derived-variable checks (e.g. model decision vs. decision implied by the checklist)
    findings += derive(task, output)[1]

    # 6. evidence excerpts must be verbatim (only when the article text is supplied)
    if article_text is not None and task.evidence_fields:
        findings += check_evidence(task, output, article_text)

    # 7. cross-variable consistency rules from the codebook
    for rule in task.consistency_rules:
        cond, then = rule["if"], rule["then"]
        if cond["variable"] in codes and _matches(codes.get(cond["variable"]), cond):
            if not _matches(codes.get(then["variable"]), then):
                findings.append(_f("warning", "consistency", rule.get("description", str(rule)), then["variable"]))
    return findings
