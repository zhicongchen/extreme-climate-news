from __future__ import annotations

import pandas as pd
import pytest

from climate_media.config import ConfigError, FieldMapping
from climate_media.loader import LoaderError, load_source


def test_load_csv_autodetect(synth_csv, default_mapping):
    loaded = load_source(synth_csv, default_mapping)
    assert loaded.fmt == ".csv"
    assert loaded.column_map["article_id"] == "doc_id"
    assert loaded.column_map["text"] == "body"
    assert loaded.column_map["outlet"] == "newspaper"
    assert loaded.column_map["title"] == "title"
    assert loaded.column_map["publication_date"] == "pub_date"
    assert loaded.column_map["url"] == "url"
    assert len(loaded.df) == 8


def test_load_xlsx(synth_xlsx, default_mapping):
    loaded = load_source(synth_xlsx, default_mapping)
    assert loaded.fmt == ".xlsx"
    assert loaded.column_map["article_id"] == "doc_id"
    assert loaded.column_map["text"] == "body"


def test_explicit_mapping_takes_precedence(synth_csv):
    fm = FieldMapping(
        mapping={"article_id": "doc_id", "text": "body", "outlet": "newspaper"}
    )
    loaded = load_source(synth_csv, fm)
    assert loaded.column_map["article_id"] == "doc_id"
    assert loaded.column_map["text"] == "body"


def test_explicit_mapping_missing_column_raises(synth_csv):
    fm = FieldMapping(mapping={"article_id": "does_not_exist"})
    with pytest.raises(ConfigError):
        load_source(synth_csv, fm)


def test_required_field_unresolvable_raises(tmp_path):
    path = tmp_path / "no_id.csv"
    pd.DataFrame({"body": ["x"], "title": ["t"]}).to_csv(path, index=False)
    with pytest.raises(ConfigError):
        load_source(path, FieldMapping())


def test_missing_file_raises(default_mapping):
    with pytest.raises(LoaderError):
        load_source("/nonexistent/file.csv", default_mapping)


def test_unsupported_format_raises(tmp_path, default_mapping):
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    with pytest.raises(LoaderError):
        load_source(path, default_mapping)
