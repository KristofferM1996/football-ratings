"""Check the files a visitor receives before any local rebuild."""

import csv
import json
import sqlite3

import pytest

from football import data
from football.archive import results_panel
from football.data import ROOT


def test_offline_demo(db):
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    assert results_panel(db) in html
    assert 'id="guide"' in html and 'id="method"' in html
    assert "World Cup 2026" in html
    assert (ROOT / "explore/preview.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert all(
        marker not in html
        for marker in (
            "/*DATA*/",
            "<!--ART-->",
            "/*STYLE*/",
            "<!--RESULTS-->",
            "<script src=",
        )
    )
    assert (ROOT / "football/archive.css").read_text(encoding="utf-8") in html
    encoded = html.split('type="application/json">')[1].split("</script>")[0]
    columns, rows = json.loads(encoded)
    assert len(rows) == 50091
    key = columns.index("line")
    assert len({row[key] for row in rows}) == len(rows)
    for name in ("home", "away", "date", "hg", "ag", "kind", "ph", "pd", "pa"):
        assert name in columns
    first = dict(zip(columns, rows[0], strict=True))
    assert (first["home"], first["away"], first["hg"], first["ag"]) == (
        "Switzerland",
        "Luxembourg",
        1,
        2,
    )


def test_demo_claims(db):
    assert db.execute("""SELECT count(*) FROM upsets WHERE tournament='FIFA World Cup'
                           AND date LIKE '2026-%'""").fetchone() == (13,)
    assert db.execute("""SELECT count(*) FROM matches WHERE home='Norway'
                           OR away='Norway'""").fetchone() == (884,)
    years = db.execute("""SELECT segment FROM breakdown WHERE segment GLOB '20??'
        GROUP BY segment HAVING min(CASE WHEN model='Elo' THEN log_loss END)
        < min(CASE WHEN model<>'Elo' THEN log_loss END)""").fetchall()
    assert len(years) == 7


def test_winner_first(db):
    with (ROOT / "explore/all.csv").open(encoding="utf8", newline="") as f:
        expected = db.execute("SELECT home,hg,ag,away FROM upsets ORDER BY rank")
        for row, (home, hg, ag, away) in zip(csv.DictReader(f), expected, strict=True):
            assert row["Opponent"] == (away if hg > ag else home)
            assert row["Score"] == f"{max(hg, ag)}–{min(hg, ag)}"


def test_missing_data_explains_first_run(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "ROOT", tmp_path)
    with pytest.raises(FileNotFoundError, match=r"ratings\.py --download"):
        data.load(sqlite3.connect(":memory:"))


def test_changed_snapshot_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "ROOT", tmp_path)
    (tmp_path / "football").mkdir()
    (tmp_path / "football/checksums.txt").write_bytes(
        (ROOT / "football/checksums.txt").read_bytes()
    )
    (tmp_path / "raw").mkdir()
    for name in data.HEADERS:
        (tmp_path / f"raw/{name}.csv").write_bytes(b"wrong snapshot")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        data.load(sqlite3.connect(":memory:"))
