"""Validate the featured match from raw record through both public pages."""

import csv
import sqlite3
import xml.etree.ElementTree as ET
from contextlib import closing

import pytest

from evidence import match_trace
from football.data import ROOT
from football.milan import LINE, feature, programme


def test_match_record_and_public_art(db):
    with (ROOT / "raw/results.csv").open(encoding="utf8", newline="") as f:
        row = next(r for line, r in enumerate(csv.DictReader(f), 2) if line == LINE)
    assert [
        row[k]
        for k in ("home_team", "home_score", "away_score", "away_team", "date", "city")
    ] == ["Italy", "1", "4", "Norway", "2025-11-16", "Milan"]
    image = (ROOT / "explore/milan.svg").read_text(encoding="utf8")
    assert ET.fromstring(image).findtext("{*}title").startswith("Italy 1–4 Norway")
    assert programme(db) == image
    assert feature(db) in (ROOT / "docs/results.html").read_text(encoding="utf8")


def test_sql_walkthrough(db):
    with closing(sqlite3.connect(":memory:")) as copy:
        db.backup(copy)
        copy.executescript("""create temp view raw_results as select * from results;
            create temp view strength as select * from team_history;""")
        rows = copy.execute(
            (ROOT / "sql/milan.sql").read_text(encoding="utf8")
        ).fetchall()
    assert len(rows) == 3
    assert [(r[5], r[6]) for r in rows] == [
        ("Elo", 14.99),
        ("Last ten", 53.29),
        ("Venue", 26.44),
    ]
    assert all(r[7:] == (2072.02, 1941.47, 35.62, 1977.09) for r in rows)
    assert match_trace(db) in (ROOT / "docs/dbt/index.html").read_text(encoding="utf8")


def test_form_and_venue_example(db):
    html = feature(db)
    assert html.count("<li>") == 20

    def form(team):
        return db.execute(
            """select goals_for,goals_against from team_history
            where team=? and date<'2025-11-16' order by date desc,line desc limit 10""",
            (team,),
        ).fetchall()

    wins = sum(a > b for a, b in form("Norway"))
    losses = sum(a < b for a, b in form("Italy"))
    assert (wins, losses) == (9, 3)
    chances = dict(
        db.execute("select model,p_away from forecasts where line=?", (LINE,))
    )
    assert chances["Last ten"] == pytest.approx(
        (wins + losses + 5 * chances["Venue"]) / 25
    )
    gap = db.execute(
        "select home_elo-away_elo from archive where line=?", (LINE,)
    ).fetchone()[0]
    ratio = 10 ** (gap / 400)
    neutral = 1 / (1 + ratio + 0.7 * ratio**0.5)
    assert chances["Elo"] < neutral < ratio * neutral
    assert f"{neutral:.2%}" in html
