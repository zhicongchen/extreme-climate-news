"""End-to-end Phase 1 orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

import pandas as pd

from .builder import build_articles
from .config import FieldMapping
from .export import build_normalized_dataframe
from .include_id import IncludeIDAssigner
from .loader import load_source
from .models import Article, QualitySummary, ValidationReport
from .quality import summarize_quality
from .validation import validate_articles


@dataclass
class ProcessResult:
    articles: list[Article]
    validation_report: ValidationReport
    quality_summary: QualitySummary
    normalized_df: pd.DataFrame
    column_map: dict[str, str]
    include_id_mapping_path: Optional[Path] = None


def process(
    source_path: str,
    field_mapping: FieldMapping,
    include_id_mapping: Optional[str | Path] = None,
    date_range_min: Optional[date] = None,
    date_range_max: Optional[date] = None,
) -> ProcessResult:
    """Load, build, assign Include_ID, validate, summarize, and normalize.

    ``include_id_mapping`` is the path to the persisted Global_ID -> Include_ID
    mapping. When provided, existing assignments are reused and new ones are
    persisted. ``date_range_min``/``date_range_max`` are informational only and
    never exclude rows.
    """
    loaded = load_source(source_path, field_mapping)
    articles = build_articles(loaded)

    assigner = IncludeIDAssigner(include_id_mapping)
    include_ids = assigner.assign([a.article_id for a in articles])
    for article, inc in zip(articles, include_ids):
        article.include_id = inc
    saved_mapping = assigner.save()

    report = validate_articles(articles, loaded.column_map)
    summary = summarize_quality(
        articles, loaded.column_map, str(loaded.source_path), date_range_min, date_range_max
    )
    normalized = build_normalized_dataframe(loaded.df, articles, field_mapping.column_prefix)
    return ProcessResult(
        articles=articles,
        validation_report=report,
        quality_summary=summary,
        normalized_df=normalized,
        column_map=loaded.column_map,
        include_id_mapping_path=saved_mapping,
    )
