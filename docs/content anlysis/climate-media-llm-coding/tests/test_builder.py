from __future__ import annotations

from datetime import date

from climate_media.builder import build_articles, coerce_date
from climate_media.loader import load_source


def test_builder_maps_and_preserves_raw(synth_csv, default_mapping):
    loaded = load_source(synth_csv, default_mapping)
    articles = build_articles(loaded)

    assert len(articles) == 8
    first = articles[0]
    assert first.article_id == "A001"
    assert first.text == "Full text one."
    assert first.outlet == "Daily Post"
    assert first.region == "澳门"
    assert first.title == "Heatwave hits"
    assert first.publication_date == date(2023, 7, 1)
    assert first.url == "http://x/1"
    # raw preserves every original column and value
    assert first.raw["extra_notes"] == "n1"
    assert first.raw["doc_id"] == "A001"


def test_coerce_date_variants():
    assert coerce_date("2023-07-01") == date(2023, 7, 1)
    assert coerce_date("2023/07/01") == date(2023, 7, 1)
    assert coerce_date("2023年7月1日") == date(2023, 7, 1)
    assert coerce_date("20230701") == date(2023, 7, 1)
    assert coerce_date("not-a-date") is None
    assert coerce_date("") is None
    assert coerce_date(None) is None
