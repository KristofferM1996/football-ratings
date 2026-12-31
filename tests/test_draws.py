import xml.etree.ElementTree as ET

import pytest

from football.data import ROOT
from football.profiles import draw_sheet, team_sheet
from football.uncertainty import interval


def test_forecasts_keep_original_win_ratio(db):
    n, error, normalization, smallest, ratio = db.execute("""
        SELECT count(*),max(abs(original-p_draw)),max(abs(home_p+away_p+revised-1)),
               min(min(home_p,away_p,revised)),max(abs(home_p*p_away-away_p*p_home))
        FROM draw_replay JOIN forecasts USING(line) WHERE model='Elo'""").fetchone()
    assert n == 6717 and smallest > 0
    assert max(error, normalization, ratio) < 1e-12


def test_selection_and_empty_history(db):
    assert db.execute("SELECT DISTINCT prior FROM draw_replay").fetchall() == [(50,)]
    assert db.execute("SELECT DISTINCT games FROM draw_trials").fetchall() == [(9795,)]
    assert db.execute(
        "SELECT previous_games,previous_draws FROM draw_inputs ORDER BY date LIMIT 1"
    ).fetchone() == (0, 0)


def test_strictly_earlier_dates(db):
    # Reconstruct peer counts independently for a day with tied fixtures.
    row = db.execute("""SELECT date,gap_band,pace_band,friendly,min(previous_games),
           max(previous_games),min(previous_draws),max(previous_draws)
        FROM draw_inputs WHERE date>='2020-01-01'
        GROUP BY date,gap_band,pace_band,friendly ORDER BY count(*) DESC LIMIT 1""").fetchone()
    n, d = db.execute(
        """SELECT count(*),sum(drawn) FROM draw_inputs WHERE date<?
        AND gap_band=? AND pace_band=? AND friendly=?""",
        row[:4],
    ).fetchone()
    assert row[4:] == (n, n, d, d)


def test_no_same_day_goals(db):
    team, day = db.execute(
        "SELECT team,date FROM multiple_games ORDER BY date DESC LIMIT 1"
    ).fetchone()
    expected = db.execute(
        """SELECT (coalesce(sum(hg+ag),0)+13.0)/(count(*)+5)
        FROM matches WHERE (home=? OR away=?) AND date>=date(?,'-730 days') AND date<?""",
        (team, team, day, day),
    ).fetchone()[0]
    values = db.execute(
        "SELECT goals_per_game FROM tempo JOIN matches USING(line) WHERE team=? AND date=?",
        (team, day),
    ).fetchall()
    assert len(values) > 1 and all(v == pytest.approx(expected) for (v,) in values)


def test_draw_sheet(db):
    result = draw_sheet(db)
    ET.fromstring(result)
    assert result == (ROOT / "draws.svg").read_text(encoding="utf-8")
    assert "34.33%" in result and "34.21%" in result
    assert db.execute("""SELECT games,picked,correct_draws,correct FROM draw_summary
           WHERE model='Adaptive' AND period='Overall'""").fetchone() == (
        6717,
        9,
        3,
        4071,
    )


def test_monthly_resampling(db):
    assert interval([(2, 4), (1, 2)], 100) == (0.5, 0.5)
    assert interval([(1, 2), (-4, 6)], 100) == interval([(1, 2), (-4, 6)], 100)
    for ref, n, reduction, lo, hi in db.execute(
        "SELECT reference,games,loss_reduction,low,high FROM uncertainty"
    ):
        assert n == 6717 and lo < reduction < hi
        if ref != "Elo":
            assert reduction == pytest.approx(
                db.execute(
                    "SELECT loss_reduction FROM paired WHERE baseline=?", (ref,)
                ).fetchone()[0]
            )


def test_profiles(db):
    for (team,) in db.execute("SELECT team FROM teams"):
        root = ET.fromstring(team_sheet(db, team))
        assert team in root.findtext("{*}title")
    with pytest.raises(ValueError, match="Unknown team"):
        team_sheet(db, "missing team")
