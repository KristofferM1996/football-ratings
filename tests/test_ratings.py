import sqlite3

import pytest

from football.data import ROOT
from ratings import TEST, probabilities, replay


def test_snapshot(db):
    assert db.execute(
        "select count(*),min(date),max(date) from matches"
    ).fetchone() == (50091, "1872-11-30", "2026-11-17")
    assert db.execute(
        "select count(*) from matches where tournament='FIFA World Cup' and date like '2026%'"
    ).fetchone() == (104,)
    assert db.execute("select count(*) from ratings").fetchone() == (337,)
    assert db.execute("pragma foreign_key_check").fetchall() == []
    assert dict(db.execute("select source,count(*) from issues group by source")) == {
        "results": 2,
        "shootouts": 38,
    }


def test_history(db):
    assert not db.execute("""select line from matches left join history using(line)
        group by line having count(team)<>2 or abs(sum(change))>1e-9""").fetchall()
    assert db.execute("select sum(elo) from ratings").fetchone()[0] == pytest.approx(
        337 * 1500
    )


def test_common_sample(db):
    assert not db.execute(
        """select line from matches left join forecasts using(line)
        group by line having count(model)<>case when date>=? then 3 else 0 end""",
        (TEST,),
    ).fetchall()
    assert not db.execute("""select line from forecasts where min(p_home,p_draw,p_away)<=0
       or abs(p_home+p_draw+p_away-1)>1e-10""").fetchall()
    assert db.execute("select distinct games from metrics").fetchall() == [(6717,)]


def test_venue():
    h, d, a = probabilities(0, 0.7)
    assert h == a and d > 0
    assert probabilities(120, 0.7)[0] > h


def test_cutoff():
    first = [("2019-12-31", [(1, "A", "B", 0, 0)])]
    assert replay(first, (32, 80, 0.7)) == replay(
        [*first, (TEST, [(2, "A", "B", 0, 2)])], (32, 80, 0.7)
    )


def test_same_day():
    con = sqlite3.connect(":memory:")
    con.executescript(
        "create table history(line,team,before,change,day_end); create table forecasts(line,model,actual,h,d,a);"
    )
    replay(
        [
            (TEST, [(1, "A", "B", 1, 0), (2, "A", "C", 1, 1)]),
            ("2020-01-02", [(3, "A", "D", 1, 2)]),
        ],
        (32, 80, 0.7),
        con,
    )
    for name in ("Elo", "Last ten", "Venue"):
        x, y, z = con.execute(
            "select h,d,a from forecasts where model=? order by line", (name,)
        ).fetchall()
        assert x == y and y != z
    assert con.execute(
        "select before from history where team='A' order by line"
    ).fetchall() == [(1500,), (1500,), (1516,)]
    con.close()


@pytest.mark.parametrize(
    "field,value",
    [
        ("home_score", "-1"),
        ("away_score", None),
        ("home_score", ""),
        ("date", "2022-02-30"),
        ("neutral", "X"),
        ("home_team", "B"),
    ],
)
def test_bad_rows(field, value):
    con = sqlite3.connect(":memory:")
    con.executescript("""create table results(line,date,home_team,away_team,home_score,away_score,tournament,city,country,neutral);
    insert into results values(1,'2022-01-01','A','B','0','1','Cup','City','Country','TRUE');""")
    con.execute(f"update results set {field}=?", (value,))
    con.executescript(
        (ROOT / "sql" / "checks.sql").read_text().split("CREATE TABLE issues")[0]
    )
    assert con.execute("select reason from reviewed").fetchone()[0]
    con.close()
