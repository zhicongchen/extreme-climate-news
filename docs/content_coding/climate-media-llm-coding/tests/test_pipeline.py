from __future__ import annotations

from datetime import date

import pandas as pd

from climate_media.pipeline import process


def test_include_id_assigned_and_persisted(tmp_path, synth_csv, default_mapping):
    mapping_path = tmp_path / "map.json"
    result = process(synth_csv, default_mapping, include_id_mapping=str(mapping_path))

    assert "std_include_id" in result.normalized_df.columns
    assert result.normalized_df["std_include_id"].iloc[0] == "INC-0001"
    assert mapping_path.exists()

    # re-run over the same source is stable
    result2 = process(synth_csv, default_mapping, include_id_mapping=str(mapping_path))
    assert list(result2.normalized_df["std_include_id"]) == list(
        result.normalized_df["std_include_id"]
    )


def test_include_id_stable_after_source_reorder(tmp_path, default_mapping):
    path = tmp_path / "r.csv"
    df = pd.DataFrame({"doc_id": ["R1", "R2", "R3"], "body": ["a", "b", "c"]})
    df.to_csv(path, index=False)
    mapping_path = tmp_path / "map.json"

    r1 = process(path, default_mapping, include_id_mapping=str(mapping_path))
    first_assign = dict(
        zip(r1.normalized_df["std_article_id"], r1.normalized_df["std_include_id"])
    )

    # reorder the source rows
    df.iloc[[2, 0, 1]].to_csv(path, index=False)
    r2 = process(path, default_mapping, include_id_mapping=str(mapping_path))
    second_assign = dict(
        zip(r2.normalized_df["std_article_id"], r2.normalized_df["std_include_id"])
    )

    # Include_ID stays keyed to Global_ID, independent of row order
    assert second_assign == first_assign
    assert list(r2.normalized_df["std_include_id"]) == ["INC-0003", "INC-0001", "INC-0002"]


def test_date_range_is_informational_only(tmp_path, default_mapping):
    path = tmp_path / "d.csv"
    pd.DataFrame(
        {
            "doc_id": ["D1", "D2", "D3"],
            "body": ["a", "b", "c"],
            "pub_date": ["2020-01-01", "2024-06-01", "2025-01-01"],
        }
    ).to_csv(path, index=False)

    result = process(
        path,
        default_mapping,
        date_range_min=date(2024, 1, 1),
        date_range_max=date(2024, 12, 31),
    )

    # nothing excluded; the date range only reports, it never filters
    assert len(result.articles) == 3
    assert len(result.normalized_df) == 3
    assert result.quality_summary.n_outside_date_range == 2


def test_all_records_processed_regardless_of_screening_metadata(tmp_path, default_mapping):
    path = tmp_path / "s.csv"
    pd.DataFrame(
        {
            "doc_id": ["S1", "S2"],
            "body": ["text one", "text two"],
            "Decision_Conflict": ["Yes", "No"],
            "Screening_Decision": ["Exclude", "Include"],
        }
    ).to_csv(path, index=False)

    result = process(path, default_mapping)

    # every record is retained; screening metadata is preserved but never used
    # to include or exclude articles
    assert len(result.articles) == 2
    assert "Decision_Conflict" in result.normalized_df.columns
    assert "Screening_Decision" in result.normalized_df.columns
