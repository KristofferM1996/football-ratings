"""Build the page where you choose a team and see its rating through time."""

import json
from datetime import date
from itertools import groupby
from pathlib import Path

from football.archive import FIRST_DAY


def histories(db):
    """Per team: closing rating each match day, the record and the biggest shocks.

    Days are stored as the gap since the previous one, which keeps the file small.
    """
    teams = {}
    rows = db.execute("""SELECT DISTINCT team,date,day_end FROM team_history
        ORDER BY team,date""")
    for team, games in groupby(rows, lambda r: r[0]):
        days, elo, previous = [], [], 0
        for _, day, rating in games:
            number = (date.fromisoformat(day) - FIRST_DAY).days
            days.append(number - previous)
            elo.append(round(rating, 1))
            previous = number
        teams[team] = {"days": days, "elo": elo, "won": [], "lost": []}
    for team, *record in db.execute("""SELECT team,sum(goals_for>goals_against),
        sum(goals_for=goals_against),sum(goals_for<goals_against)
        FROM team_history GROUP BY team"""):
        teams[team]["record"] = record
    for day, home, hg, ag, away, winner, chance in db.execute(
        "SELECT date,home,hg,ag,away,winner,observed_p FROM upsets ORDER BY rank"
    ):
        loser = away if winner == home else home
        game = [day, home, hg, ag, away, round(chance, 4)]
        for team, kind in ((winner, "won"), (loser, "lost")):
            if len(teams[team][kind]) < 5:
                teams[team][kind].append(game)
    return teams


def teams_page(db):
    payload = json.dumps(
        {"first": FIRST_DAY.isoformat(), "teams": histories(db)},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    template = Path(__file__).with_suffix(".template").read_text(encoding="utf-8")
    count = db.execute("SELECT count(*) FROM teams").fetchone()[0]
    return template.replace("{{teams}}", str(count)).replace(
        "/*DATA*/", payload.replace("<", "\\u003c")
    )
