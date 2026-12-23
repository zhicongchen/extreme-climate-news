"""Standardized internal data model and validation/quality report types."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class Article(BaseModel):
    """Standardized, fidelity-preserving representation of one news article.

    ``text`` holds the full article body exactly as loaded from the source; it
    is never truncated, summarized, translated, or rewritten. Every original
    source column and value is preserved verbatim in ``raw`` and is carried
    through to the normalized export alongside the standardized columns.
    """

    model_config = ConfigDict(extra="forbid")

    article_id: str
    include_id: Optional[str] = None
    text: str
    outlet: Optional[str] = None
    region: Optional[str] = None
    title: Optional[str] = None
    publication_date: Optional[date] = None
    url: Optional[str] = None

    raw: dict[str, Any] = Field(default_factory=dict)
    source_file: Optional[str] = None
    source_row: Optional[int] = None


class IssueSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


class IssueType(str, Enum):
    DUPLICATE_ID = "duplicate_id"
    MISSING_ID = "missing_id"
    MISSING_TEXT = "missing_text"
    EMPTY_TEXT = "empty_text"
    INVALID_DATE = "invalid_date"


class ValidationIssue(BaseModel):
    issue_type: IssueType
    severity: IssueSeverity
    message: str
    count: int
    affected_ids: list[str] = Field(default_factory=list)
    affected_rows: list[int] = Field(default_factory=list)


class ValidationReport(BaseModel):
    total: int
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity is IssueSeverity.ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity is IssueSeverity.WARNING]

    @property
    def is_valid(self) -> bool:
        return not self.errors


class QualitySummary(BaseModel):
    source_file: Optional[str] = None
    n_rows: int = 0
    n_unique_ids: int = 0
    n_missing_id: int = 0
    n_duplicate_id: int = 0
    n_missing_text: int = 0
    n_empty_text: int = 0
    n_missing_outlet: int = 0
    n_missing_region: int = 0
    n_missing_title: int = 0
    n_missing_url: int = 0
    n_invalid_date: int = 0
    date_min: Optional[date] = None
    date_max: Optional[date] = None
    date_range_min: Optional[date] = None
    date_range_max: Optional[date] = None
    n_outside_date_range: int = 0
    outlet_counts: dict[str, int] = Field(default_factory=dict)
    region_counts: dict[str, int] = Field(default_factory=dict)
    resolved_columns: dict[str, str] = Field(default_factory=dict)
