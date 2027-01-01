"""Build a portable match report with embedded data and no remote requests."""

import json
from datetime import date
from html import escape
from pathlib import Path

from football.poster import art


def results_panel(db):
    """Use exactly the evaluation rows used for the report."""
    scores = db.execute("""SELECT model,games,correct,accuracy,log_loss
        FROM breakdown WHERE segment='Overall' ORDER BY log_loss""").fetchall()
    results = {name: correct for name, _, correct, _, _ in scores}
    gain = results["Elo"] - results["Last ten"]
    games = scores[0][1]
    rows = "".join(
        f"<tr><th scope='row'>{escape(name)}</th><td>{hits:,}</td><td>{acc:.2%}</td><td>{loss:.4f}</td></tr>"
        for name, _, hits, acc, loss in scores
    )
    draws, chosen = db.execute("""SELECT count(*),sum(hit) FROM scores
                               WHERE model='Elo' AND actual=1""").fetchone()
    years = {}
    for year, name, loss in db.execute("""SELECT segment,model,log_loss FROM breakdown
                                       WHERE segment GLOB '20??'"""):
        years.setdefault(year, {})[name] = loss
    best = sum(min(v, key=v.get) == "Elo" for v in years.values())
    lead = (
        "every test year"
        if best == len(years)
        else f"{best} of {len(years)} test years"
    )
    return f"""<p class="tiny">Model results &nbsp; / &nbsp; {min(years)}–{max(years)}</p>
    <h2 id="model-title">Did Elo beat recent form?</h2>
    <p>Elo got <strong>{gain:,} more results right</strong> than the last-ten model across {games:,} matches. Each model picked a home win, a draw or an away win.</p>
    <table><thead><tr><th>Model</th><th>Correct</th><th>Accuracy</th><th>Log loss</th></tr></thead>
    <tbody>{rows}</tbody></table>
    <p class="tip">Lower log loss is better. It measures how much probability each model gave the outcome that happened.</p>
    <p><strong>Draws</strong> · Elo assigned a draw probability in every match. It correctly picked {chosen:,} of the {draws:,} draws as the most likely outcome. The same model still had the lowest log loss in {lead}.</p>
    <h3>Where the numbers come from</h3>
    <p>Python replays the matches one day at a time. SQL checks the records and compares Elo with two simpler models. Last ten uses each team’s recent form. Venue uses past outcomes on home or neutral grounds.</p>"""


FIRST_DAY = date(1872, 1, 1)
SCALE = 10_000_000


def compact(db):
    """One list per column, with each name stored once.

    The page works out the draw chance, the winner and the type of result itself.
    """
    rows = db.execute("""SELECT date,home,away,hg,ag,tournament,city,country,neutral,
        home_elo,away_elo,home_prior,away_prior,p_home,p_away,line
        FROM archive ORDER BY observed_p,date,line""").fetchall()
    (
        day,
        home,
        away,
        hg,
        ag,
        cup,
        city,
        country,
        neutral,
        eh,
        ea,
        nh,
        na,
        ph,
        pa,
        line,
    ) = zip(*rows, strict=True)
    teams = sorted({*home, *away})
    cups = sorted(set(cup))
    spots = list(zip(city, country, strict=True))
    places = sorted(set(spots))

    def index(values, names):
        position = {name: i for i, name in enumerate(names)}
        return [position[v] for v in values]

    return {
        "first": FIRST_DAY.isoformat(),
        "scale": SCALE,
        "bonus": db.execute("SELECT max(home_bonus) FROM archive").fetchone()[0],
        "teams": teams,
        "cups": cups,
        "places": places,
        "columns": {
            "day": [(date.fromisoformat(d) - FIRST_DAY).days for d in day],
            "home": index(home, teams),
            "away": index(away, teams),
            "hg": hg,
            "ag": ag,
            "cup": index(cup, cups),
            "place": index(spots, places),
            "neutral": neutral,
            "eh": [round(v, 1) for v in eh],
            "ea": [round(v, 1) for v in ea],
            "nh": nh,
            "na": na,
            "ph": [round(v * SCALE) for v in ph],
            "pa": [round(v * SCALE) for v in pa],
            "line": line,
        },
    }


def archive_page(db):
    payload = json.dumps(compact(db), ensure_ascii=False, separators=(",", ":"))
    first, last, upsets = db.execute("""SELECT min(substr(date,1,4)),
        max(substr(date,1,4)),sum(kind='Upset') FROM archive""").fetchone()
    template = Path(__file__).with_suffix(".template").read_text(encoding="utf-8")
    css = Path(__file__).with_suffix(".css").read_text(encoding="utf-8")
    for marker, value in {
        "/*STYLE*/": css,
        "<!--ART-->": art(),
        "<!--RESULTS-->": results_panel(db),
        "{{first}}": first,
        "{{last}}": last,
        "{{upsets}}": f"{upsets:,}",
        # Never let data terminate the script element.
        "/*DATA*/": payload.replace("<", "\\u003c"),
    }.items():
        template = template.replace(marker, value)
    return template
