"""Derived variables: values computed in code from the model's answers.

A task opts in with `derive: <function name>` in task.yaml and marks the
computed variables `derived: true` in codebook.yaml. The model never sees or
writes them; they are recomputed from the stored output whenever results are
read (coded.csv, QC, reliability), so changing a rule here needs no API call.

Each function takes (task, output) and returns (derived_codes, qc_findings).
"""

from __future__ import annotations

from typing import Any, Callable

from .task import Task


def _answer(checklist: dict, key: str) -> Any:
    item = checklist.get(key)
    return item.get("answer") if isinstance(item, dict) else None


def screening_checklist(task: Task, output: dict) -> tuple[dict, list[dict]]:
    """Screening v1.2: apply Decision Rules 3-6 of Screening Criteria v2.3 to the checklist.

    Precedence follows the order of the rules (E2, E3, E4, E5); an article is
    included only if no exclusion applies, extreme weather is a substantive
    subject, and at least one of I1-I4 is met. Rule E1 is applied before the
    API call (prefilter), so prefiltered records keep their stored decision.
    """
    checklist = output.get("checklist")
    if not isinstance(checklist, dict):          # prefiltered record or failed output
        return {}, []
    substantive = _answer(checklist, "q1_extreme_weather_substantive")
    criteria = _answer(checklist, "q2_inclusion_criteria") or []
    forecast = _answer(checklist, "q3_forecast_or_notice_only")
    incidental = _answer(checklist, "q4_incidental_or_unrelated")
    geography = _answer(checklist, "q5_geographic_basis")
    no_cause = _answer(checklist, "q6_disaster_without_weather_cause")

    if forecast == "Yes":
        rule = "E2"
    elif incidental == "Yes" or substantive == "No":
        rule = "E3"
    elif geography == "Specific events outside the study region":
        rule = "E4"
    elif no_cause == "Yes":
        rule = "E5"
    elif not [c for c in criteria if c != "None"]:
        rule = "No inclusion criterion"
    else:
        rule = "Include"
    decision = "Include" if rule == "Include" else "Exclude"

    derived = {
        "decision": decision,
        "decision_rule": rule,
        "extreme_weather_substantive": substantive,
        "inclusion_criteria": criteria if isinstance(criteria, list) else None,
        "forecast_or_notice_only": forecast,
        "incidental_or_unrelated": incidental,
        "geographic_basis": geography,
        "disaster_without_weather_cause": no_cause,
    }
    findings = []
    model_decision = (output.get("codes") or {}).get("model_decision")
    if model_decision and model_decision != decision:
        findings.append({
            "severity": "warning", "check": "decision_conflict", "variable": "decision",
            "message": f"model_decision {model_decision!r} but the checklist implies {decision!r} ({rule})",
        })
    return derived, findings


DERIVERS: dict[str, Callable[[Task, dict], tuple[dict, list[dict]]]] = {
    "screening_checklist": screening_checklist,
}


def derive(task: Task, output: dict | None) -> tuple[dict, list[dict]]:
    if not task.derive or not isinstance(output, dict):
        return {}, []
    if task.derive not in DERIVERS:
        raise KeyError(f"task.yaml derive: {task.derive!r} is not defined in codes/derive.py ({sorted(DERIVERS)})")
    return DERIVERS[task.derive](task, output)


def all_codes(task: Task, output: dict | None) -> dict:
    """The model's codes plus the derived ones (derived values win only where computed)."""
    codes = dict((output or {}).get("codes") or {})
    derived, _ = derive(task, output)
    codes.update({k: v for k, v in derived.items() if v is not None or k not in codes})
    return codes
