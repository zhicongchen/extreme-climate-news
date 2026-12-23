"""Normalized dataset export."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .models import Article

# Order of the standardized columns in the normalized dataset (text last so the
# often-long body does not crowd the leading columns).
STD_COLUMN_ORDER = ("article_id", "include_id", "outlet", "region", "title", "publication_date", "url", "text")


def build_normalized_dataframe(
    original_df: pd.DataFrame,
    articles: list[Article],
    column_prefix: str,
) -> pd.DataFrame:
    """Return a DataFrame with standardized columns plus all original columns.

    Standardized columns are added with the configured prefix (default ``std_``)
    to avoid colliding with source columns. The original columns and values are
    carried through verbatim from ``original_df``.
    """
    out = original_df.copy()

    std_columns = {
        f"{column_prefix}article_id": [a.article_id for a in articles],
        f"{column_prefix}include_id": [a.include_id for a in articles],
        f"{column_prefix}outlet": [a.outlet for a in articles],
        f"{column_prefix}region": [a.region for a in articles],
        f"{column_prefix}title": [a.title for a in articles],
        f"{column_prefix}publication_date": [a.publication_date for a in articles],
        f"{column_prefix}url": [a.url for a in articles],
        f"{column_prefix}text": [a.text for a in articles],
    }

    collisions = [c for c in std_columns if c in out.columns]
    if collisions:
        raise ValueError(
            f"Standardized column(s) {collisions} collide with original column names. "
            f"Change the column prefix (currently {column_prefix!r})."
        )

    for field in STD_COLUMN_ORDER:
        out[f"{column_prefix}{field}"] = std_columns[f"{column_prefix}{field}"]
    return out


def write_dataset(df: pd.DataFrame, path: str | Path) -> Path:
    """Write a DataFrame to a file, inferring format from the extension."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = path.suffix.lower()

    if fmt == ".csv":
        df.to_csv(path, index=False)
    elif fmt in {".xlsx", ".xls"}:
        df.to_excel(path, index=False)
    elif fmt == ".parquet":
        try:
            df.to_parquet(path, index=False)
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise ValueError(
                "Writing .parquet requires 'pyarrow'. Install it (pip install '.[parquet]') "
                "or write to .csv/.xlsx instead."
            ) from exc
    else:
        raise ValueError(f"Unsupported output format {fmt!r}")
    return path
