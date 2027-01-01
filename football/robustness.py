"""Would other settings or rules have changed the conclusion?

A separate experiment. Nothing here changes the published ratings.
Run: python -m football.robustness
"""

import csv
import math
import sqlite3
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from itertools import groupby, product

from football.data import ROOT
from ratings import GRID, START, probabilities

PUBLISHED = (48, 120, 0.7)
WIDE = tuple(
    product(
        (16, 32, 48, 56, 64, 80),
        (40, 80, 120, 140, 160, 180),
        (0.5, 0.7, 0.8, 0.9, 1.0),
    )
)
# Choose on one decade, measure on the years that follow.
WINDOWS = [
    ("1980-01-01", "1990-01-01", "2000-01-01"),
    ("1990-01-01", "2000-01-01", "2010-01-01"),
    ("2000-01-01", "2010-01-01", "2020-01-01"),
    ("2010-01-01", "2020-01-01", "2027-01-01"),
]
FRIENDLY = (0.5, 0.75, 1.0)
YEARLY_PULL = (0.0, 0.05, 0.1, 0.2)


def losses(days, settings, friendly=1.0, pull=0.0):
    """Log loss and hit per match from 1980, using the published update rule.

    friendly scales K in friendlies. pull moves a team towards 1,500 by that
    share for every year since its last match, after the first year.
    """
    k, bonus, draw = settings
    rating = defaultdict(lambda: START)
    seen = {}
    result = []
    for day, games in days:
        changes = defaultdict(float)
        today = date.fromisoformat(day).toordinal()
        if pull:
            for _, home, away, *_ in games:
                for team in (home, away):
                    idle = (today - seen.get(team, today)) / 365.25 - 1
                    if idle > 0:
                        rating[team] = (
                            START + (rating[team] - START) * (1 - pull) ** idle
                        )
                    seen[team] = today
        for _, home, away, neutral, y, is_friendly in games:
            gap = rating[home] - rating[away] + (0 if neutral else bonus)
            p = probabilities(gap, draw)
            delta = k * (friendly if is_friendly else 1) * (1 - y / 2 - p[0] - p[1] / 2)
            changes[home] += delta
            changes[away] -= delta
            if day >= WINDOWS[0][0]:
                result.append((day, -math.log(p[y]), p.index(max(p)) == y))
        for team, change in changes.items():
            rating[team] += change
    return result


def mean(rows, start, end):
    part = [(loss, hit) for day, loss, hit in rows if start <= day < end]
    return sum(x for x, _ in part) / len(part), sum(h for _, h in part), len(part)


def load_days(path=None):
    db = sqlite3.connect(path or ROOT / "output/football.sqlite")
    rows = db.execute("""SELECT date,line,home,away,neutral,
        CASE WHEN hg>ag THEN 0 WHEN hg=ag THEN 1 ELSE 2 END,tournament='Friendly'
        FROM matches ORDER BY date,line""").fetchall()
    db.close()
    return [(d, [r[1:] for r in g]) for d, g in groupby(rows, lambda r: r[0])]


DAYS = []


def start_worker():
    DAYS.extend(load_days())


def trial(job):
    rows = losses(DAYS, *job)
    return job, {w: (mean(rows, *w[:2]), mean(rows, *w[1:])) for w in WINDOWS}


def main():
    jobs = [(s,) for s in WIDE]
    jobs += [
        (PUBLISHED, f, p) for f, p in product(FRIENDLY, YEARLY_PULL) if (f, p) != (1, 0)
    ]
    with ProcessPoolExecutor(4, initializer=start_worker) as pool:
        scores = dict(pool.map(trial, jobs, chunksize=4))
    out = []

    def best(name, candidates, windows):
        for w in windows:
            job = min(candidates, key=lambda j: (scores[j][w][0][0], j))
            (chosen, _, _), (later, hits, games) = scores[job][w]
            (k, bonus, draw), friendly, pull = (*job, 1.0, 0.0)[:3]
            period = f"{w[1][:4]}-{int(w[2][:4]) - 1}"
            out.append(
                (
                    name,
                    f"{w[0][:4]}-{int(w[1][:4]) - 1}",
                    period,
                    k,
                    bonus,
                    draw,
                    friendly,
                    pull,
                    round(chosen, 5),
                    round(later, 5),
                    hits,
                    games,
                )
            )

    last = WINDOWS[-1:]
    fixed = (PUBLISHED,)
    best("Published settings", [fixed], WINDOWS)
    best("Published grid", [(s,) for s in GRID], WINDOWS)
    best("Wider grid", [(s,) for s in WIDE], WINDOWS)
    best(
        "Friendlies count less",
        [fixed, *((PUBLISHED, f, 0.0) for f in FRIENDLY[:-1])],
        last,
    )
    best(
        "Inactive teams move to 1500",
        [fixed, *((PUBLISHED, 1.0, p) for p in YEARLY_PULL[1:])],
        last,
    )
    best("Both rules", [j for j in scores if j[0] == PUBLISHED], last)
    for friendly in FRIENDLY[:-1]:
        best(f"Friendlies at {friendly:.0%}", [(PUBLISHED, friendly, 0.0)], last)
    for pull in YEARLY_PULL[1:]:
        best(f"Inactive pull {pull:.0%} a year", [(PUBLISHED, 1.0, pull)], last)
    path = ROOT / "explore/robustness.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "experiment,chosen_on,measured_on,k,home,draw,friendly_weight,yearly_pull,"
            "loss_when_chosen,loss_later,correct,games".split(",")
        )
        writer.writerows(out)
    for row in out:
        print(*row, sep="  ")


if __name__ == "__main__":
    main()
