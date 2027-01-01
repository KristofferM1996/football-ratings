import xml.etree.ElementTree as ET

import pytest

from football.data import ROOT
from football.report import render


def test_report_matches_snapshot(db):
    report = render(db)
    assert report == (ROOT / "report.svg").read_text(encoding="utf8")
    tree = ET.fromstring(report)
    values = list(tree.itertext())
    assert "60.58%" in values and "South Africa" in values
    assert "12.28%" in values and "20.6%" in values


def test_pairing(db):
    for baseline, games, win, lose, both, wrong, delta in db.execute(
        "SELECT * FROM paired"
    ):
        assert win + lose + both + wrong == games == 6717
        assert win + both == 4069
        assert delta > 0
        if baseline == "Last ten":
            assert (win, lose) == (905, 399)


def test_no_missing_bins(db):
    rows = db.execute("""SELECT model,outcome,sum(games),sum(games*observed)
    FROM calibration GROUP BY model,outcome""").fetchall()
    assert len(rows) == 9
    for _, outcome, n, total in rows:
        assert n == 6717
        assert total == pytest.approx(
            {"Home": 3207, "Away": 1980, "Draw": 1530}[outcome]
        )


def test_years_and_venues(db):
    for model in ["Elo", "Venue", "Last ten"]:
        rows = dict(
            db.execute("SELECT segment,games FROM breakdown WHERE model=?", (model,))
        )
        assert sum(n for key, n in rows.items() if key.isdigit()) == rows["Overall"]
        assert rows["Neutral"] + rows["Home ground"] == rows["Overall"]
        assert rows["World Cup 2026"] == 104


def test_brier(db):
    _model, actual, h, d, a, score = db.execute(
        "SELECT model,actual,p_home,p_draw,p_away,brier FROM predictions WHERE model='Elo' ORDER BY line LIMIT 1"
    ).fetchone()
    assert score == pytest.approx(
        sum((p - int(i == actual)) ** 2 for i, p in enumerate((h, d, a)))
    )


def test_norway_away(db):
    row = db.execute("""SELECT goals_for,goals_against,p_win,p_loss,change,day_end-before
      FROM team_history WHERE team='Norway' AND date='2025-11-16'""").fetchone()
    assert row == pytest.approx(
        (4, 1, 0.14991853136, 0.63423251355, 35.62353557, 35.62353557)
    )
    assert db.execute(
        "SELECT count(*) FROM team_history WHERE date<'2020-01-01' AND p_win IS NOT NULL"
    ).fetchone() == (0,)


def test_audit(db):
    assert db.execute("SELECT count(*) FROM audit").fetchone() == (40,)
    assert db.execute(
        "SELECT hg,ag FROM audit WHERE action='Excluded' ORDER BY line"
    ).fetchall() == [("2", "1"), ("1", "2")]
    assert db.execute(
        "SELECT missing FROM completeness WHERE field='minute'"
    ).fetchone() == (254,)


def test_possible_repeats_stay_in_the_ratings(db):
    rows = db.execute("SELECT line,later_line FROM possible_repeats").fetchall()
    assert len(rows) == 12 and (49768, 49783) in rows
    assert (
        db.execute("""SELECT count(*) FROM possible_repeats r
        JOIN matches a ON a.line=r.line JOIN matches b ON b.line=r.later_line""").fetchone()
        == (12,)
    )


def test_three_outcomes(db):
    assert db.execute(
        "SELECT count(*),sum(hit) FROM scores WHERE model='Elo' AND actual=1"
    ).fetchone() == (1530, 0)
    assert db.execute("SELECT count(*) FROM surprises").fetchone() == (6717,)
