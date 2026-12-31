"""Build a portable match report with embedded data and no remote requests."""

import json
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
    return f"""<p class="tiny">Model results &nbsp; / &nbsp; 2020–2026</p>
    <h2 id="model-title">Did Elo beat recent form?</h2>
    <p>Elo got <strong>{gain:,} more results right</strong> than the last-ten model across {games:,} matches. Each model picked a home win, a draw or an away win.</p>
    <table><thead><tr><th>Model</th><th>Correct</th><th>Accuracy</th><th>Log loss</th></tr></thead>
    <tbody>{rows}</tbody></table>
    <p class="tip">Lower log loss is better. It measures how much probability each model gave the outcome that happened.</p>
    <p><strong>Draws</strong> · Elo assigned a draw probability in every match. It correctly picked {chosen:,} of the {draws:,} draws as the most likely outcome. The same model still had the lowest log loss in every test year.</p>
    <h3>Where the numbers come from</h3>
    <p>Python replays the matches one day at a time. SQL checks the records and compares Elo with two simpler models. Last ten uses each team’s recent form. Venue uses past outcomes on home or neutral grounds.</p>"""


def build_archive(db, destination):
    cursor = db.execute("""SELECT date,home,away,hg,ag,tournament,city,country,neutral,
        round(home_elo,1) AS eh,round(away_elo,1) AS ea,home_bonus AS bonus,
        home_prior AS nh,away_prior AS na,round(p_home,9) AS ph,round(p_draw,9) AS pd,
        round(p_away,9) AS pa,kind,line
        FROM archive ORDER BY observed_p,date,line""")
    columns = [item[0] for item in cursor.description]
    payload = json.dumps(
        [columns, cursor.fetchall()], ensure_ascii=False, separators=(",", ":")
    )
    # Never let data terminate the script element.
    template = Path(__file__).with_suffix(".template").read_text(encoding="utf-8")
    css = Path(__file__).with_suffix(".css").read_text(encoding="utf-8")
    template = template.replace("/*STYLE*/", css).replace("<!--ART-->", art())
    template = template.replace("<!--RESULTS-->", results_panel(db))
    destination.write_text(
        template.replace("/*DATA*/", payload.replace("<", "\\u003c")),
        encoding="utf-8",
        newline="\n",
    )
