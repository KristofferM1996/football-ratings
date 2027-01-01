import itertools
import json
import math

import pytest
from conftest import outside

from football.archive import build_archive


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


def test_offline_report(db):
    from io import StringIO

    class Target(StringIO):
        def write_text(self, value, **kwargs):
            self.write(value)

    path = Target()
    try:
        build_archive(db, path)
        html = path.getvalue()
        payload = html.split('type="application/json">')[1].split("</script>")[0]
        cols, rows = json.loads(payload)
        assert len(rows) == 50091
        assert rows[0][cols.index("away")] == "Luxembourg"
        assert math.isclose(rows[0][cols.index("pa")], 0.00447, abs_tol=0.000005)
        assert outside(html) == [] and "/*DATA*/" not in html
    finally:
        path.close()
