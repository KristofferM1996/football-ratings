"""Test the published model on matches played after its rules were locked.

The rules below were committed on 2 January 2027, before any of the matches they
are measured on. Nothing here changes the published ratings or the settings.
Run: python -m football.new_matches
"""

import csv
import math
import re
import sqlite3
from datetime import date
from itertools import groupby
from urllib.request import urlopen

from football.data import HEADERS, load
from football.robustness import PUBLISHED
from ratings import replay

URL = (
    "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
)
FIRST = "2027-01-03"  # earlier matches update the ratings, but are not measured
WIDER = (56, 140, 0.8)  # the best settings from the wider grid
ENOUGH = 1000  # no conclusion with fewer matches than this


def read_new(lines, last, today):
    """Valid matches after the last pinned date, and the number of rows set aside."""
    reader = csv.reader(lines, strict=True)
    fields = HEADERS["results"].split()
    if next(reader, None) != fields:
        raise ValueError("Unexpected header in the newest source")
    found, problems = {}, 0
    for row in reader:
        if len(row) != len(fields):
            raise ValueError("Unexpected number of fields in the newest source")
        day, home, away, hg, ag, *_, neutral = (x.strip() for x in row)
        if date.fromisoformat(day).isoformat() <= last:
            continue
        if hg in ("", "NA") and ag in ("", "NA"):
            continue  # listed, but not played yet
        valid = (
            day <= today
            and home
            and away
            and home != away
            and re.fullmatch("[0-9]+", hg)
            and re.fullmatch("[0-9]+", ag)
            and neutral in ("TRUE", "FALSE")
        )
        if not valid:
            problems += 1
            continue
        hg, ag = int(hg), int(ag)
        y = 0 if hg > ag else 1 if hg == ag else 2
        found.setdefault((day, home, away), []).append((int(neutral == "TRUE"), y))
    # As in the published data: rows that share a key are all set aside.
    problems += sum(len(rows) for rows in found.values() if len(rows) > 1)
    return [(*key, *r[0]) for key, r in found.items() if len(r) == 1], problems


def measure(old, new, first=FIRST):
    """Log loss and correct results per model, on the matches from the first date."""
    offset = max(r[1] for r in old)
    rows = old + [
        (day, offset + i, home, away, neutral, y)
        for i, (day, home, away, neutral, y) in enumerate(new, 1)
    ]
    rows.sort()
    days = [(d, [r[1:] for r in g]) for d, g in groupby(rows, lambda r: r[0])]
    measured = {r[1] for r in rows if r[1] > offset and r[0] >= first}
    result = {}
    for settings, names in (
        (PUBLISHED, {"Elo": "Elo, published", "Last ten": "Last ten"}),
        (WIDER, {"Elo": "Elo, wider grid"}),
    ):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE forecasts(line,model,y,home,draw,away)")
        db.execute("CREATE TABLE history(line,team,before,delta,after)")
        replay(days, settings, db)
        scores = {name: [] for name in names.values()}
        for line, model, y, *p in db.execute("SELECT * FROM forecasts"):
            if line in measured and model in names:
                scores[names[model]].append((-math.log(p[y]), p.index(max(p)) == y))
        db.close()
        for name, s in scores.items():
            loss = sum(x for x, _ in s) / len(s) if s else None
            result[name] = (len(s), sum(hit for _, hit in s), loss)
    return result


def report(result, problems, unknown, last, today):
    games = result["Elo, published"][0]
    text = [
        "## The published model on new matches",
        "",
        f"Checked {today}. The newest match in the source is from {last}. "
        f"Matches from {FIRST} are measured.",
        "",
    ]
    if games:
        text += [
            "| Model | Matches | Correct | Log loss |",
            "| --- | ---: | ---: | ---: |",
        ]
        for name, (n, correct, loss) in sorted(result.items(), key=lambda x: x[1][2]):
            text.append(f"| {name} | {n:,} | {correct:,} | {loss:.4f} |")
        text.append("")
    if games < ENOUGH:
        text.append(f"{games:,} of {ENOUGH:,} matches so far. Too early to conclude.")
    else:
        text.append("There are enough matches to compare. Lowest log loss is best.")
    if problems:
        text.append(f"\n{problems} rows were set aside because they were not valid.")
    if unknown:
        text.append(
            f"\nNames not seen before, which start at 1,500: {', '.join(unknown)}."
        )
    return "\n".join(text) + "\n"


def main():
    db = sqlite3.connect(":memory:")
    load(db)
    old = db.execute("""SELECT date,line,home,away,neutral,
        CASE WHEN hg>ag THEN 0 WHEN hg=ag THEN 1 ELSE 2 END
        FROM matches ORDER BY date,line""").fetchall()
    db.close()
    with urlopen(URL, timeout=60) as response:
        lines = response.read().decode("utf-8-sig").splitlines()
    today = date.today().isoformat()
    new, problems = read_new(lines, old[-1][0], today)
    known = {team for r in old for team in r[2:4]}
    unknown = sorted({team for r in new for team in r[1:3]} - known)
    last = max([old[-1][0], *(r[0] for r in new)])
    print(report(measure(old, new), problems, unknown, last, today))


if __name__ == "__main__":
    main()
