from __future__ import annotations

import pandas as pd
import pytest

from climate_media.builder import build_articles
from climate_media.loader import load_source
from climate_media.models import IssueSeverity, IssueType
from climate_media.validation import validate_articles


@pytest.fixture
def built(synth_csv, default_mapping):
    loaded = load_source(synth_csv, default_mapping)
    return build_articles(loaded), loaded


def test_validation_flags_expected_issues(built):
    articles, loaded = built
    report = validate_articles(articles, loaded.column_map)

    by_type = {i.issue_type: i for i in report.issues}
    assert by_type[IssueType.DUPLICATE_ID].count == 2
    assert by_type[IssueType.MISSING_ID].count == 1
    assert by_type[IssueType.EMPTY_TEXT].count == 1
    assert by_type[IssueType.MISSING_TEXT].count == 1
    assert by_type[IssueType.INVALID_DATE].count == 1

    assert not report.is_valid
    assert by_type[IssueType.INVALID_DATE].severity is IssueSeverity.WARNING
    # every non-warning issue is an error
    assert all(i.severity is IssueSeverity.ERROR for i in report.errors)


def test_duplicate_id_reports_duplicate_rows(built):
    articles, loaded = built
    report = validate_articles(articles, loaded.column_map)
    dup = next(i for i in report.issues if i.issue_type is IssueType.DUPLICATE_ID)
    assert dup.affected_ids == ["A001"]
    assert dup.affected_rows == [0, 2]


def test_validation_clean_data_is_valid(tmp_path, default_mapping):
    path = tmp_path / "clean.csv"
    pd.DataFrame(
        {
            "doc_id": ["C1", "C2"],
            "body": ["text one", "text two"],
            "newspaper": ["DP", "DP"],
            "pub_date": ["2023-01-01", "2023-01-02"],
        }
    ).to_csv(path, index=False)

    loaded = load_source(path, default_mapping)
    articles = build_articles(loaded)
    report = validate_articles(articles, loaded.column_map)

    assert report.is_valid
    assert report.issues == []
