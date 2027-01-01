"""Lightweight contract checks without a workspace, SDK, dbt or credentials."""

from types import SimpleNamespace

import pytest

import warehouse


def test_upload_only_contains_verified_snapshot():
    files = warehouse.verified_files()
    assert {name: len(data.splitlines()) - 1 for name, data in files.items()} == {
        "results.csv": 50093,
        "goalscorers.csv": 47914,
        "former_names.csv": 36,
        "shootouts.csv": 734,
    }


def test_upload_rejects_modified_input(monkeypatch, tmp_path):
    (tmp_path / "football").mkdir()
    (tmp_path / "raw").mkdir()
    (tmp_path / "football/checksums.txt").write_bytes(
        (warehouse.ROOT / "football/checksums.txt").read_bytes()
    )
    (tmp_path / "raw/results.csv").write_bytes(b"Modified snapshot")
    monkeypatch.setattr(warehouse, "ROOT", tmp_path)
    with pytest.raises(warehouse.LocalError, match="Unexpected snapshot"):
        warehouse.verified_files()


@pytest.mark.parametrize(
    "size,serverless,count",
    [
        ("Small", True, 1),
        ("2X-Small", False, 1),
        ("2X-Small", True, 2),
        ("2X-Small", True, 0),
    ],
)
def test_warehouse_selection_fails_closed(size, serverless, count):
    endpoint = SimpleNamespace(cluster_size=size, enable_serverless_compute=serverless)
    client = SimpleNamespace(
        warehouses=SimpleNamespace(list=lambda: [endpoint] * count)
    )
    with pytest.raises(RuntimeError, match="2X-Small"):
        warehouse.select_warehouse(client)


def test_compare_detects_missing_duplicate_and_incorrect_history():
    from reconcile import differences

    first = (1, "Home", 1500.0, 5.0, 1505.0)
    other = (1, "Away", 1500.0, -5.0, 1495.0)
    assert differences([first, other], [other, first]) == (2, 0, 0)
    assert differences([first, other], [first, first])[1] == 2
    assert differences([first], [(*first[:-1], 1506.0)]) == (1, 1, 1)
    assert differences([first], [(*first[:-1], float("nan"))])[1] == 1
