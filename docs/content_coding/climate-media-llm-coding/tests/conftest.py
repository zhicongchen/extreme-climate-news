"""Shared fixtures: synthetic news records for all tests.

These records deliberately include the edge cases the pipeline must catch:
duplicate ids, a missing id, whitespace-only text, missing text, an
unparseable date, and a missing outlet.
"""

from __future__ import annotations

import pandas as pd
import pytest

from climate_media.config import FieldMapping

SYNTHETIC_RECORDS = [
    {"doc_id": "A001", "title": "Heatwave hits", "body": "Full text one.",
     "newspaper": "Daily Post", "region": "澳门", "pub_date": "2023-07-01", "url": "http://x/1", "extra_notes": "n1"},
    {"doc_id": "A002", "title": "Flood alert", "body": "Full text two.",
     "newspaper": "Daily Post", "region": "澳门", "pub_date": "2023-07-02", "url": "http://x/2", "extra_notes": "n2"},
    {"doc_id": "A001", "title": "Duplicate id", "body": "Full text three.",
     "newspaper": "Daily Post", "region": "澳门", "pub_date": "2023-07-03", "url": "http://x/3", "extra_notes": "n3"},
    {"doc_id": "", "title": "No id", "body": "Full text four.",
     "newspaper": "Daily Post", "region": "澳门", "pub_date": "2023-07-04", "url": "http://x/4", "extra_notes": "n4"},
    {"doc_id": "A005", "title": "Empty text", "body": "   ",
     "newspaper": "Daily Post", "region": "澳门", "pub_date": "2023-07-05", "url": "http://x/5", "extra_notes": "n5"},
    {"doc_id": "A006", "title": "Missing text", "body": "",
     "newspaper": "Daily Post", "region": "澳门", "pub_date": "2023-07-06", "url": "http://x/6", "extra_notes": "n6"},
    {"doc_id": "A007", "title": "Bad date", "body": "Full text seven.",
     "newspaper": "Daily Post", "region": "香港", "pub_date": "not-a-date", "url": "http://x/7", "extra_notes": "n7"},
    {"doc_id": "A008", "title": "Missing outlet", "body": "Full text eight.",
     "newspaper": "", "region": "香港", "pub_date": "2023-07-08", "url": "http://x/8", "extra_notes": "n8"},
]


@pytest.fixture
def synth_df() -> pd.DataFrame:
    return pd.DataFrame(SYNTHETIC_RECORDS)


@pytest.fixture
def synth_csv(tmp_path, synth_df) -> str:
    path = tmp_path / "articles.csv"
    synth_df.to_csv(path, index=False)
    return str(path)


@pytest.fixture
def synth_xlsx(tmp_path, synth_df) -> str:
    path = tmp_path / "articles.xlsx"
    synth_df.to_excel(path, index=False)
    return str(path)


@pytest.fixture
def default_mapping() -> FieldMapping:
    return FieldMapping()
