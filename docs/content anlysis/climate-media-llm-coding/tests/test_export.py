from __future__ import annotations

import pytest

from climate_media.builder import build_articles
from climate_media.export import build_normalized_dataframe
from climate_media.loader import load_source
from climate_media.pipeline import process


def test_normalized_preserves_original_columns(synth_csv, default_mapping):
    result = process(synth_csv, default_mapping)
    df = result.normalized_df

    # standardized columns present
    for col in ("std_article_id", "std_text", "std_outlet", "std_region", "std_title", "std_url"):
        assert col in df.columns

    # original columns preserved verbatim
    assert "extra_notes" in df.columns
    assert list(df["extra_notes"]) == [f"n{i}" for i in range(1, 9)]

    # whitespace-only text preserved verbatim (not stripped/rewritten)
    assert df.loc[4, "std_text"] == "   "
    assert df.loc[4, "body"] == "   "


def test_column_prefix_collision_raises(synth_csv, default_mapping):
    loaded = load_source(synth_csv, default_mapping)
    articles = build_articles(loaded)
    # an empty prefix makes standardized columns (e.g. "title", "url") collide
    # with the original columns of the same name, which must be rejected.
    with pytest.raises(ValueError):
        build_normalized_dataframe(loaded.df, articles, column_prefix="")
