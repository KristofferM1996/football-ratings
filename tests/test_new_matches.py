"""The test on new matches must use the published model, and nothing it has seen."""

import pytest

from football.data import HEADERS
from football.new_matches import FIRST, measure, read_new, report

HEAD = ",".join(HEADERS["results"].split())


def outcomes(db):
    return db.execute("""SELECT date,line,home,away,neutral,
        CASE WHEN hg>ag THEN 0 WHEN hg=ag THEN 1 ELSE 2 END
        FROM matches ORDER BY date,line""").fetchall()


def test_gives_the_published_result_on_known_matches(db):
    """Treat 2026 as new. The scores must equal the stored ones for 2026."""
    rows = outcomes(db)
    old = [r for r in rows if r[0] < "2026-01-01"]
    new = [(r[0], *r[2:]) for r in rows if r[0] >= "2026-01-01"]
    result = measure(old, new, "2026-01-01")
    for name, model in (("Elo, published", "Elo"), ("Last ten", "Last ten")):
        expected = db.execute(
            """SELECT count(*),sum(hit),avg(loss) FROM scores s
            JOIN matches m USING(line) WHERE model=? AND m.date>='2026-01-01'""",
            (model,),
        ).fetchone()
        assert result[name] == pytest.approx(expected)


def test_only_matches_after_the_lock_are_measured(db):
    old = outcomes(db)
    new = [
        ("2026-12-01", "Norway", "Sweden", 0, 0),
        (FIRST, "Norway", "Denmark", 0, 0),
    ]
    with_early, without = measure(old, new), measure(old, new[1:])
    assert {r[0] for r in with_early.values()} == {1}
    # The earlier win still counts towards Norway's rating.
    assert with_early["Elo, published"][2] < without["Elo, published"][2]


def test_rows_that_cannot_be_used():
    lines = [
        HEAD,
        "2026-11-17,A,B,1,0,Cup,X,Y,FALSE",  # already in the pinned data
        "2027-02-01,A,B,2,0,Cup,X,Y,TRUE",
        "2027-02-02,A,B,NA,NA,Cup,X,Y,FALSE",  # not played
        "2027-02-03,A,A,1,0,Cup,X,Y,FALSE",
        "2027-02-04,A,B,x,0,Cup,X,Y,FALSE",
        "2027-02-05,A,B,1,0,Cup,X,Y,FALSE",  # the same match twice
        "2027-02-05,A,B,0,1,Cup,X,Y,FALSE",
        "2028-01-01,A,B,1,0,Cup,X,Y,FALSE",  # in the future
    ]
    new, problems = read_new(lines, "2026-11-17", "2027-03-01")
    assert new == [("2027-02-01", "A", "B", 1, 0)]
    assert problems == 5
    with pytest.raises(ValueError, match="header"):
        read_new(["something,else"], "2026-11-17", "2027-03-01")


def test_report_waits_for_enough_matches(db):
    empty = report(measure(outcomes(db), []), 0, [], "2026-11-17", "2027-01-02")
    assert "0 of 1,000" in empty and "| Model" not in empty
    full = report(
        {"Elo, published": (1000, 600, 0.9), "Last ten": (1000, 500, 1.0)},
        0,
        [],
        "2028-01-01",
        "2028-01-02",
    )
    assert "Too early" not in full and full.index("Elo") < full.index("Last ten")
