"""Check the files a visitor receives before any local rebuild."""

import csv
import hashlib
import sqlite3
from datetime import timedelta

import pytest
from conftest import outside

from football import data
from football.archive import FIRST_DAY, archive_page
from football.comparison import comparison
from football.data import ROOT
from football.teams import histories, teams_page


@pytest.mark.parametrize(
    "name,build",
    [("index", archive_page), ("results", comparison), ("teams", teams_page)],
)
def test_published_page_is_up_to_date(db, name, build):
    saved = (ROOT / f"docs/{name}.html").read_text(encoding="utf-8")
    fresh = build(db)
    if saved != fresh:
        # Show one spot. A full comparison of files this large takes many minutes.
        at = next(
            (i for i, (a, b) in enumerate(zip(saved, fresh, strict=False)) if a != b),
            min(len(saved), len(fresh)),
        )
        pytest.fail(
            f"docs/{name}.html is out of date. Run ratings.py --publish. "
            f"Saved: {saved[at - 40 : at + 40]!r} New: {fresh[at - 40 : at + 40]!r}"
        )


def test_preview_picture():
    picture = (ROOT / "docs/preview.png").read_bytes()
    assert picture.startswith(b"\x89PNG\r\n\x1a\n")
    for page in ("index", "results", "teams"):
        html = (ROOT / f"docs/{page}.html").read_text(encoding="utf-8")
        assert "football-ratings/preview.png" in html


def test_team_page(db):
    teams = histories(db)
    assert len(teams) == 337
    norway = teams["Norway"]
    assert sum(norway["record"]) == 884
    assert len(norway["days"]) == len(norway["elo"])
    last = FIRST_DAY + timedelta(days=sum(norway["days"]))
    assert (last.isoformat(), norway["elo"][-1]) == db.execute("""SELECT date,
        round(elo,1) FROM ratings WHERE team='Norway'""").fetchone()
    assert outside(teams_page(db)) == []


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


@pytest.mark.parametrize(
    "content,message",
    [
        (b"", "Unexpected header"),
        (b"current,former,start_date,end_date\nA,B,2000-01-01\n", "line 2"),
    ],
)
def test_broken_file_is_explained(monkeypatch, tmp_path, content, message):
    monkeypatch.setattr(data, "ROOT", tmp_path)
    monkeypatch.setattr(data, "HEADERS", {"former_names": data.HEADERS["former_names"]})
    (tmp_path / "football").mkdir()
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw/former_names.csv").write_bytes(content)
    (tmp_path / "football/checksums.txt").write_text(
        f"former_names.csv {hashlib.sha256(content).hexdigest()}"
    )
    with pytest.raises(ValueError, match=message):
        data.load(sqlite3.connect(":memory:"))
