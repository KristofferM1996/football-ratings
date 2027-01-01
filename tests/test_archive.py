import itertools
import json
import re
from datetime import date, timedelta

import pytest
from conftest import outside

from football.archive import archive_page


def test_archive_covers_all_matches(db):
    assert db.execute(
        "SELECT count(*),min(date),max(date) FROM archive"
    ).fetchone() == (50091, "1872-11-30", "2026-11-17")
    assert db.execute("SELECT count(*) FROM upsets").fetchone() == (9678,)
    assert db.execute("""SELECT count(*) FROM archive WHERE abs(p_home+p_draw+p_away-1)>1e-10
        OR min(p_home,p_draw,p_away)<=0""").fetchone() == (0,)


def test_matches_original_forecasts(db):
    errors = db.execute("""SELECT count(*),max(abs(a.p_home-f.p_home)),max(abs(a.p_draw-f.p_draw)),
           max(abs(a.p_away-f.p_away)) FROM archive a JOIN forecasts f USING(line)
           WHERE model='Elo'""").fetchone()
    assert errors[0] == 6717 and max(errors[1:]) < 1e-12


def test_rankings(db):
    rows = db.execute(
        "SELECT rank,date,winner,observed_p FROM upsets ORDER BY rank"
    ).fetchall()
    assert rows[0][:3] == (1, "2008-09-10", "Luxembourg")
    assert rows[0][3] == pytest.approx(0.00447, abs=0.000005)
    assert all(a[3] <= b[3] for a, b in itertools.pairwise(rows))
    assert db.execute(
        "SELECT winner FROM upsets WHERE tournament='FIFA World Cup' ORDER BY rank LIMIT 1"
    ).fetchone() == ("Cameroon",)
    assert db.execute(
        "SELECT date FROM upsets WHERE winner='Norway' ORDER BY rank LIMIT 1"
    ).fetchone() == ("1957-06-12",)
    assert db.execute(
        "SELECT count(*) FROM upsets WHERE min(home_prior,away_prior)>=10"
    ).fetchone() == (8906,)


def test_earlier_experience(db):
    for team, day in db.execute("SELECT team,date FROM multiple_games"):
        prior = db.execute(
            "SELECT count(*) FROM matches WHERE date<? AND (home=? OR away=?)",
            (day, team, team),
        ).fetchone()[0]
        rows = db.execute(
            "SELECT CASE WHEN home=? THEN home_prior ELSE away_prior END FROM archive WHERE date=? AND (home=? OR away=?)",
            (team, day, team, team),
        )
        assert all(n == prior for (n,) in rows)


def page_matches(html):
    """Read the matches back the way the page does."""
    data = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
    keys = data["columns"]
    for values in zip(*keys.values(), strict=True):
        m = dict(zip(keys, values, strict=True))
        m["date"] = (
            date.fromisoformat(data["first"]) + timedelta(days=m["day"])
        ).isoformat()
        m["home"], m["away"] = data["teams"][m["home"]], data["teams"][m["away"]]
        m["cup"], m["place"] = data["cups"][m["cup"]], data["places"][m["place"]]
        m["ph"], m["pa"] = m["ph"] / data["scale"], m["pa"] / data["scale"]
        m["pd"] = 1 - m["ph"] - m["pa"]
        hg, ag = m["hg"], m["ag"]
        upset = m["ph"] < m["pa"] if hg > ag else m["pa"] < m["ph"]
        m["kind"] = "Draw" if hg == ag else "Upset" if upset else "Other win"
        yield m


def test_page_has_every_match(db):
    html = archive_page(db)
    assert outside(html) == []
    assert not re.search(r"/\*[A-Z]+\*/|<!--[A-Z]+-->|\{\{", html)
    expected = db.execute("""SELECT line,date,home,away,hg,ag,tournament,city,country,
        neutral,home_prior,away_prior,kind,p_home,p_draw,p_away
        FROM archive ORDER BY observed_p,date,line""").fetchall()
    for m, row in zip(page_matches(html), expected, strict=True):
        assert row[:13] == (
            *(m[k] for k in ("line", "date", "home", "away", "hg", "ag", "cup")),
            *m["place"],
            *(m[k] for k in ("neutral", "nh", "na", "kind")),
        )
        for shown, exact in zip((m["ph"], m["pd"], m["pa"]), row[13:], strict=True):
            assert abs(shown - exact) < 1.1e-7
