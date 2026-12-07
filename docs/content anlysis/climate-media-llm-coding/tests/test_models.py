from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from climate_media.models import Article


def test_article_constructs_and_preserves_raw():
    raw = {"doc_id": "A001", "body": "Full text.", "extra": "keep me"}
    a = Article(article_id="A001", text="Full text.", raw=raw)
    assert a.raw == raw
    assert a.outlet is None
    assert a.title is None


def test_article_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        Article(article_id="A001", text="x", unknown_field=1)


def test_article_date_coerced_to_date():
    a = Article(article_id="A001", text="x", publication_date="2023-07-01")
    assert a.publication_date == date(2023, 7, 1)
