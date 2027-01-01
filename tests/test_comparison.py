"""Check the public report against independent outcome and chronology rules."""

import json
from collections import Counter
from pathlib import Path

from conftest import outside

from football.comparison import comparison


def fixtures(html):
    return json.loads(
        html.split('<script id="fixtures" type="application/json">')[1].split(
            "</script>"
        )[0]
    )


def test_offline_forecasts(db):
    html = comparison(db)
    assert outside(html) == []
    rows = fixtures(html)
    assert len(rows) == len({r[6] for r in rows}) == 6717
    assert min(r[0] for r in rows) >= "2020-01-01"
    assert Counter(r[-1] for r in rows) == {0: 905, 1: 399, 2: 3164, 3: 2249}
    assert sum(r[3] == r[4] for r in rows) == 1530
    # Rounding must not move a match across the 90% line.
    assert sum(max(r[7:10]) >= 0.9 for r in rows) == 248
    for row in rows:
        actual = (row[3] <= row[4]) + (row[3] < row[4])
        picks = []
        for probs in (row[7:10], row[10:13]):
            assert abs(sum(probs) - 1) < 2e-7
            picks.append(probs.index(max(probs)) == actual)
        assert (
            tuple(picks)
            == [(True, False), (False, True), (True, True), (False, False)][row[-1]]
        )


def test_public_copy_matches_replay(db):
    path = Path(__file__).resolve().parents[1] / "docs/results.html"
    visible = fixtures(path.read_text(encoding="utf8"))
    expected = fixtures(comparison(db))
    for row, source in zip(visible, expected, strict=True):
        assert row[:7] == source[:7] and row[-1] == source[-1]
        assert (
            max(abs(x - y) for x, y in zip(row[7:13], source[7:13], strict=True))
            < 1e-12
        )
    example = next(r for r in visible if r[-1] == 1)
    assert example[1:5] == ["Lesotho", "Gabon", 2, 1]
    assert (f"{example[7]:.1%}", f"{example[10]:.1%}") == ("17.8%", "40.8%")


def test_same_day_example(db):
    rows = db.execute("""select before,change,day_end from team_history
        where team='Saint Kitts and Nevis' and date='2025-05-25' order by line""").fetchall()
    assert len(rows) == 2
    assert [round(delta, 2) for _, delta, _ in rows] == [11.28, -14.70]
    for opening, _, closing in rows:
        assert round(opening, 2) == 1264.27 and round(closing, 2) == 1260.85
        assert abs(opening + sum(delta for _, delta, _ in rows) - closing) < 1e-9
