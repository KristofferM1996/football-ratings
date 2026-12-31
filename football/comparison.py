"""Build an offline, fixture-level audit of the two competing forecasts."""

import json
from pathlib import Path

from football.milan import feature


def comparison(db):
    rows = db.execute("""
        SELECT m.date,m.home,m.away,m.hg,m.ag,m.tournament,m.line,
               e.p_home,e.p_draw,e.p_away,b.p_home,b.p_draw,b.p_away,
               CASE WHEN e.hit AND b.hit THEN 2 WHEN e.hit THEN 0
                    WHEN b.hit THEN 1 ELSE 3 END AS bucket
        FROM matches m JOIN scores e USING(line) JOIN scores b USING(line)
        WHERE e.model='Elo' AND b.model='Last ten'
        ORDER BY m.date DESC,m.line DESC
    """).fetchall()
    counts = db.execute("""
        SELECT elo_only,baseline_only,both_correct,both_wrong FROM paired
        WHERE baseline='Last ten'
    """).fetchone()
    if tuple(sum(row[-1] == i for row in rows) for i in range(4)) != counts:
        raise ValueError("Fixture groups disagree with paired evaluation")
    template = Path(__file__).with_suffix(".template").read_text(encoding="utf8")
    template = template.replace("<!--MILAN-->", feature(db))
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    bands = db.execute(
        "SELECT lower_pct,games,predicted,observed FROM confidence_bands ORDER BY lower_pct"
    ).fetchall()
    template = template.replace("/*BANDS*/", json.dumps(bands))
    return template.replace("/*FIXTURES*/", payload.replace("<", "\\u003c"))
