from __future__ import annotations

from datetime import date

from climate_media.builder import build_articles
from climate_media.loader import load_source
from climate_media.quality import summarize_quality


def test_quality_summary_counts(synth_csv, default_mapping):
    loaded = load_source(synth_csv, default_mapping)
    articles = build_articles(loaded)
    s = summarize_quality(articles, loaded.column_map, "articles.csv")

    assert s.n_rows == 8
    assert s.n_unique_ids == 6
    assert s.n_missing_id == 1
    assert s.n_duplicate_id == 1
    assert s.n_missing_text == 1
    assert s.n_empty_text == 1
    assert s.n_missing_outlet == 1
    assert s.n_invalid_date == 1
    assert s.date_min == date(2023, 7, 1)
    assert s.date_max == date(2023, 7, 8)
    assert s.outlet_counts == {"Daily Post": 7}
    assert s.region_counts == {"澳门": 6, "香港": 2}
    assert s.n_missing_region == 0
    assert s.resolved_columns["article_id"] == "doc_id"
