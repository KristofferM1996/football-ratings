"""The experiment must start from exactly the published model."""

import csv

import pytest

from football.data import ROOT
from football.robustness import PUBLISHED, WIDE, losses, mean
from ratings import GRID


def test_same_rule_as_the_published_model(db):
    from itertools import groupby

    rows = db.execute("""SELECT date,line,home,away,neutral,
        CASE WHEN hg>ag THEN 0 WHEN hg=ag THEN 1 ELSE 2 END,tournament='Friendly'
        FROM matches ORDER BY date,line""")
    days = [(d, [r[1:] for r in g]) for d, g in groupby(rows, lambda r: r[0])]
    result = losses(days, PUBLISHED)
    loss, hits, games = mean(result, "2020-01-01", "2027-01-01")
    expected = db.execute(
        "SELECT log_loss,correct,games FROM breakdown WHERE segment='Overall' AND model='Elo'"
    ).fetchone()
    assert (loss, hits, games) == pytest.approx(expected)
    chosen = db.execute("SELECT min(loss) FROM validation").fetchone()[0]
    assert mean(result, "2010-01-01", "2020-01-01")[0] == pytest.approx(chosen)


def test_saved_results():
    assert set(GRID) <= set(WIDE)
    with (ROOT / "explore/robustness.csv").open(encoding="utf8", newline="") as f:
        rows = {(r["experiment"], r["measured_on"]): r for r in csv.DictReader(f)}
    wide = rows["Wider grid", "2020-2026"]
    assert (wide["k"], wide["home"], wide["draw"]) == ("56", "140", "0.8")
    assert wide["correct"] == "4064"
    both = rows["Both rules", "2020-2026"]
    assert (both["friendly_weight"], both["yearly_pull"]) == ("1.0", "0.0")
