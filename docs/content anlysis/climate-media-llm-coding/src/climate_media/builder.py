"""Build standardized Article objects from a loaded DataFrame."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from .loader import LoadedData
from .models import Article
from .utils import is_missing, to_native


def _as_str(value: Any) -> Optional[str]:
    """Return a value as a string, or None when it is empty/whitespace-only.

    Non-missing values are stringified without stripping, so content whitespace
    is preserved.
    """
    if is_missing(value):
        return None
    return str(value)


def coerce_date(value: Any) -> Optional[date]:
    """Tolerantly parse a date/datetime-like value into a ``date``.

    Returns None when the value is missing or cannot be parsed.
    """
    if is_missing(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        return None
    text = str(value).strip()
    for fmt in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y.%m.%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y.%m.%d %H:%M:%S",
        "%Y年%m月%d日",
        "%Y年%m月%d日 %H:%M:%S",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y%m%d",
    ):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def build_articles(loaded: LoadedData) -> list[Article]:
    """Convert a loaded DataFrame into standardized Article objects."""
    df = loaded.df
    cmap = loaded.column_map

    id_col = cmap["article_id"]
    text_col = cmap["text"]
    outlet_col = cmap.get("outlet")
    region_col = cmap.get("region")
    title_col = cmap.get("title")
    url_col = cmap.get("url")
    date_col = cmap.get("publication_date")

    articles: list[Article] = []
    for row_idx, (index_label, row) in enumerate(df.iterrows()):
        raw = {col: to_native(row[col]) for col in df.columns}

        article_id = _as_str(raw.get(id_col)) or ""

        text_value = raw.get(text_col)
        if text_value is None or (isinstance(text_value, str) and text_value == ""):
            text = ""
        else:
            text = text_value if isinstance(text_value, str) else str(text_value)

        try:
            source_row = int(index_label)
        except (TypeError, ValueError):
            source_row = None

        articles.append(
            Article(
                article_id=article_id,
                text=text,
                outlet=_as_str(raw.get(outlet_col)) if outlet_col else None,
                region=_as_str(raw.get(region_col)) if region_col else None,
                title=_as_str(raw.get(title_col)) if title_col else None,
                publication_date=coerce_date(raw.get(date_col)) if date_col else None,
                url=_as_str(raw.get(url_col)) if url_col else None,
                raw=raw,
                source_file=str(loaded.source_path),
                source_row=source_row,
            )
        )
    return articles
