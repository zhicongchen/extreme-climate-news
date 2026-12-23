"""Validation of standardized articles."""

from __future__ import annotations

from collections import Counter

from .models import Article, IssueSeverity, IssueType, ValidationIssue, ValidationReport
from .utils import is_missing

MAX_REPORTED = 50


def validate_articles(articles: list[Article], column_map: dict[str, str]) -> ValidationReport:
    """Validate articles and return a report of issues.

    Errors: missing id, duplicate id, missing text, empty (whitespace-only) text.
    Warnings: non-empty date values that could not be parsed.
    """
    issues: list[ValidationIssue] = []
    total = len(articles)

    missing_id_rows = [i for i, a in enumerate(articles) if a.article_id == ""]
    if missing_id_rows:
        issues.append(
            ValidationIssue(
                issue_type=IssueType.MISSING_ID,
                severity=IssueSeverity.ERROR,
                message="article_id is missing (empty cell).",
                count=len(missing_id_rows),
                affected_rows=missing_id_rows[:MAX_REPORTED],
            )
        )

    non_empty_ids = [a.article_id for a in articles if a.article_id != ""]
    dup_counts = Counter(non_empty_ids)
    dup_ids = sorted(k for k, v in dup_counts.items() if v > 1)
    if dup_ids:
        dup_set = set(dup_ids)
        dup_rows = [i for i, a in enumerate(articles) if a.article_id in dup_set]
        issues.append(
            ValidationIssue(
                issue_type=IssueType.DUPLICATE_ID,
                severity=IssueSeverity.ERROR,
                message=f"{len(dup_ids)} article_id value(s) appear more than once.",
                count=sum(dup_counts[k] for k in dup_ids),
                affected_rows=dup_rows[:MAX_REPORTED],
                affected_ids=dup_ids[:MAX_REPORTED],
            )
        )

    missing_text_rows = [i for i, a in enumerate(articles) if a.text == ""]
    if missing_text_rows:
        issues.append(
            ValidationIssue(
                issue_type=IssueType.MISSING_TEXT,
                severity=IssueSeverity.ERROR,
                message="text is missing (empty cell).",
                count=len(missing_text_rows),
                affected_rows=missing_text_rows[:MAX_REPORTED],
            )
        )

    empty_text_rows = [
        i for i, a in enumerate(articles) if a.text != "" and a.text.strip() == ""
    ]
    if empty_text_rows:
        issues.append(
            ValidationIssue(
                issue_type=IssueType.EMPTY_TEXT,
                severity=IssueSeverity.ERROR,
                message="text is present but contains only whitespace.",
                count=len(empty_text_rows),
                affected_rows=empty_text_rows[:MAX_REPORTED],
            )
        )

    if "publication_date" in column_map:
        date_col = column_map["publication_date"]
        invalid_rows = [
            i
            for i, a in enumerate(articles)
            if not is_missing(a.raw.get(date_col)) and a.publication_date is None
        ]
        if invalid_rows:
            issues.append(
                ValidationIssue(
                    issue_type=IssueType.INVALID_DATE,
                    severity=IssueSeverity.WARNING,
                    message=f"{len(invalid_rows)} non-empty date value(s) could not be parsed.",
                    count=len(invalid_rows),
                    affected_rows=invalid_rows[:MAX_REPORTED],
                )
            )

    return ValidationReport(total=total, issues=issues)
