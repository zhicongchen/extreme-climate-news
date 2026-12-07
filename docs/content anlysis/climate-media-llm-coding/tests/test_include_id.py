from __future__ import annotations

from climate_media.include_id import IncludeIDAssigner


def test_assigns_sequential_ids():
    a = IncludeIDAssigner(None)
    assert a.assign(["X1", "X2", "X3"]) == ["INC-0001", "INC-0002", "INC-0003"]


def test_reuses_existing_mapping_after_reorder(tmp_path):
    path = tmp_path / "map.json"
    a = IncludeIDAssigner(path)
    a.assign(["A", "B", "C"])
    a.save()

    b = IncludeIDAssigner(path)
    assert b.assign(["C", "A", "B"]) == ["INC-0003", "INC-0001", "INC-0002"]


def test_incremental_addition_preserves_existing(tmp_path):
    path = tmp_path / "map.json"
    a = IncludeIDAssigner(path)
    a.assign(["A", "B"])
    a.save()

    b = IncludeIDAssigner(path)
    # "C" is new and must not renumber existing identifiers
    assert b.assign(["A", "C", "B"]) == ["INC-0001", "INC-0003", "INC-0002"]
    b.save()

    c = IncludeIDAssigner(path)
    assert c.mapping == {"A": "INC-0001", "B": "INC-0002", "C": "INC-0003"}


def test_unique_given_unique_global_ids():
    a = IncludeIDAssigner(None)
    gids = [f"G{i}" for i in range(50)]
    ids = a.assign(gids)
    assert len(ids) == 50
    assert len(set(ids)) == 50


def test_missing_global_id_gets_none():
    a = IncludeIDAssigner(None)
    assert a.assign(["A", "", "B"]) == ["INC-0001", None, "INC-0002"]


def test_save_returns_none_without_path():
    a = IncludeIDAssigner(None)
    a.assign(["A"])
    assert a.save() is None
