"""Check published figures using the underlying probabilities and raw scores."""

import csv
import json
import sqlite3
from collections import Counter
from contextlib import closing

import pytest

from football.data import ROOT
from ratings import replay


def test_published_bands(db):
    page = (ROOT / "docs/results.html").read_text(encoding="utf8")
    bands = json.loads(
        page.split('<script id="bandData" type="application/json">')[1].split(
            "</script>"
        )[0]
    )
    assert [b[0] for b in bands] == list(range(30, 100, 10))
    assert sum(b[1] for b in bands) == 6717
    for lower, n, forecast, won in bands:
        rows = db.execute(
            """
            select p_home,p_draw,p_away,hg,ag from forecasts join matches using(line)
            where model='Elo' and max(p_home,p_draw,p_away)>=? and max(p_home,p_draw,p_away)<?
        """,
            (lower / 100, (lower + 10) / 100),
        ).fetchall()
        assert len(rows) == n
        assert all(max(h, a) > d for h, d, a, _, _ in rows)
        assert sum(max(h, a) for h, _, a, _, _ in rows) / n == pytest.approx(
            forecast, abs=1e-7
        )
        hits = sum(hg > ag if h >= a else ag > hg for h, _, a, hg, ag in rows)
        assert hits / n == pytest.approx(won, abs=1e-7)
        assert (won > forecast) == (lower >= 80)


def test_certain_forecast_stays_in_the_top_band():
    with closing(sqlite3.connect(":memory:")) as con:
        con.executescript(
            """create table predictions(line,date,home,away,hg,ag,actual,observed_p,
            p_home,p_draw,p_away,hit,model);
            insert into predictions values(1,'2026-01-01','A','B',1,0,0,1,1,0,0,1,'Elo');"""
            + (ROOT / "sql/confidence.sql").read_text(encoding="utf8")
        )
        assert con.execute("select lower_pct from confidence_bands").fetchall() == [
            (90,)
        ]


def test_favourite_csv(db):
    with (ROOT / "explore/favourites.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 248
    assert Counter(r["Outcome"] for r in rows) == {"Win": 239, "Draw": 8, "Defeat": 1}
    assert sum(float(r["Win probability"]) for r in rows) == pytest.approx(
        231.13116, abs=1e-5
    )
    ids = set()
    for r in rows:
        key = int(r["Source line"])
        ids.add(key)
        day, h, a, hg, ag, ph, pd, pa = db.execute(
            """
            select date,home,away,hg,ag,p_home,p_draw,p_away from predictions
            where model='Elo' and line=?""",
            (key,),
        ).fetchone()
        assert (day, h, a, hg, ag) == (
            r["Date"],
            r["Home"],
            r["Away"],
            int(r["Home goals"]),
            int(r["Away goals"]),
        )
        assert r["Favourite"] == (h if ph > pa else a)
        assert max(ph, pa) >= 0.9
        assert float(r["Win probability"]) == round(max(ph, pa), 8)
        assert float(r["Draw probability"]) == round(pd, 8)
        assert r["Outcome"] == (
            "Draw" if hg == ag else "Win" if (hg > ag) == (ph > pa) else "Defeat"
        )
        if r["Outcome"] == "Defeat":
            assert key == 48976 and a == "Somalia"
    assert len(ids) == 248


def test_changing_a_result_only_affects_later_forecasts(db):
    # Replay the actual snapshot twice. Reverse a result on a two-fixture day.
    from itertools import groupby

    rows = db.execute("""select date,line,home,away,neutral,
        case when hg>ag then 0 when hg=ag then 1 else 2 end
        from matches order by date,line""").fetchall()

    def forecasts(reverse):
        days = [
            (
                day,
                [
                    (line, h, a, neutral, 2 - y if reverse and line == 48318 else y)
                    for _, line, h, a, neutral, y in games
                ],
            )
            for day, games in groupby(rows, lambda row: row[0])
        ]
        with closing(sqlite3.connect(":memory:")) as con:
            con.executescript(
                "create table history(line,team,before,change,day_end);create table forecasts(line,model,actual,h,d,a);"
            )
            replay(days, (48, 120, 0.7), con)
            return {
                (line, model): (h, d, a)
                for line, model, h, d, a in con.execute(
                    "select line,model,h,d,a from forecasts"
                )
            }

    original = forecasts(False)
    changed = forecasts(True)
    assert original.keys() == changed.keys()
    dates = {r[1]: r[0] for r in rows}
    differences = {k for k in original if original[k] != changed[k]}
    assert min(dates[line] for line, _ in differences) > "2025-05-25"
    assert {name for _, name in differences} == {"Elo", "Last ten", "Venue"}
