"""Data quality summary."""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Optional

from .models import Article, QualitySummary
from .utils import is_missing


def summarize_quality(
    articles: list[Article],
    column_map: dict[str, str],
    source_file: Optional[str] = None,
    date_range_min: Optional[date] = None,
    date_range_max: Optional[date] = None,
) -> QualitySummary:
    """Compute a data quality summary over standardized articles.

    ``date_range_min``/``date_range_max`` are informational only: they count
    how many dated articles fall outside the configured research period but
    never exclude any article.
    """
    non_empty_ids = [a.article_id for a in articles if a.article_id != ""]
    unique_ids = set(non_empty_ids)

    dates = [a.publication_date for a in articles if a.publication_date is not None]

    invalid_date = 0
    if "publication_date" in column_map:
        date_col = column_map["publication_date"]
        invalid_date = sum(
            1
            for a in articles
            if not is_missing(a.raw.get(date_col)) and a.publication_date is None
        )

    outlet_counts = dict(Counter(a.outlet for a in articles if a.outlet is not None))
    region_counts = dict(Counter(a.region for a in articles if a.region is not None))

    n_outside = 0
    if date_range_min is not None or date_range_max is not None:
        for a in articles:
            d = a.publication_date
            if d is None:
                continue
            if date_range_min is not None and d < date_range_min:
                n_outside += 1
            elif date_range_max is not None and d > date_range_max:
                n_outside += 1

    return QualitySummary(
        source_file=source_file,
        n_rows=len(articles),
        n_unique_ids=len(unique_ids),
        n_missing_id=sum(1 for a in articles if a.article_id == ""),
        n_duplicate_id=len(non_empty_ids) - len(unique_ids),
        n_missing_text=sum(1 for a in articles if a.text == ""),
        n_empty_text=sum(1 for a in articles if a.text != "" and a.text.strip() == ""),
        n_missing_outlet=sum(1 for a in articles if a.outlet is None),
        n_missing_region=sum(1 for a in articles if a.region is None),
        n_missing_title=sum(1 for a in articles if a.title is None),
        n_missing_url=sum(1 for a in articles if a.url is None),
        n_invalid_date=invalid_date,
        date_min=min(dates) if dates else None,
        date_max=max(dates) if dates else None,
        date_range_min=date_range_min,
        date_range_max=date_range_max,
        n_outside_date_range=n_outside,
        outlet_counts=outlet_counts,
        region_counts=region_counts,
        resolved_columns=dict(column_map),
    )
