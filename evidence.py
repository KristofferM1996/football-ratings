"""Build a public, offline catalogue from a complete dbt build and successful job."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from html import escape

from football.milan import LINE
from warehouse import PRIVATE, ROOT, SCHEMA, LocalError

ICON = """<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%23121e47'/%3E%3Cpath d='M7 23h5v-7H7zm7 0h5V9h-5zm7 0h5V5h-5z' fill='%23ffdb57'/%3E%3C/svg%3E">"""

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#faf4e4;color:#121e47;font:18px/1.45 Arial,sans-serif}
main{margin:auto;max-width:1100px;padding:34px 24px}
h1,h2{font-family:Georgia,serif;letter-spacing:-.035em;margin:10px 0}h1{font-size:clamp(36px,6vw,64px)}
h2{font-size:34px}small{font-weight:750;letter-spacing:2px;text-transform:uppercase}
a{color:#2043ae;text-underline-offset:4px}section{border-top:2px solid;padding:25px 0}
.row{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding:13px 0;border-bottom:1px solid #bccabe}
.row strong{flex:1} .pass{background:#cef195;padding:5px 14px;font-weight:bold}
code{font-size:16px}article{border-top:1px solid #bfcabf;padding:12px 0;overflow-wrap:anywhere}
article:target{background:#effacb}h3,p{margin:8px 0}pre{overflow:auto;font-size:15px;padding:12px;background:white}
header{margin-bottom:28px}summary{cursor:pointer} .flow a{padding:6px 10px;background:#e1e6f2;text-decoration:none}
.flow{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:9px 0}

#milan{background:#121e47;color:#faf4e4;padding:22px 26px;border:0;margin-bottom:22px}
#milan a{color:#ffdb56}#milan h2{font-size:clamp(26px,4vw,42px)}
#milan small{font: bold 13px 'Courier New',monospace;color:#a8d9ff}
#milan pre{color:#121e47}#milan summary{color:#ffdb56}#milan details{margin-top:20px}
.trace{display:grid;grid-template-columns:1fr 1fr 1fr;gap:20px;padding:16px 0}
.trace div{border-top:1px solid #77839d;padding-top:12px}
.trace b{display:block;font-size:27px;letter-spacing:-.03em;margin:8px 0}
.trace p{font-size:16px}
@media(max-width:720px){.trace{grid-template-columns:1fr;gap:10px}main{padding:18px 12px}#milan{padding:16px}.row{gap:8px;font-size:14px}.row code{display:none}pre{font-size:13px}}
"""


def match_trace(db):
    before, change, after = db.execute(
        "select before,change,day_end from team_history where line=? and team='Norway'",
        (LINE,),
    ).fetchone()
    chance = dict(
        db.execute("select model,p_away from forecasts where line=?", (LINE,))
    )
    query = escape((ROOT / "sql/milan.sql").read_text(encoding="utf8"))
    return f"""<section id="milan">
    <small>Worked example &nbsp; / &nbsp; Italy 1–4 Norway</small>
    <h2>One match, three forecasts</h2>
    <div class="trace">
    <div><a href="#raw_results">01 · Raw record</a><b>Line {LINE}</b>
    <p>The fixture passes the date, score and duplicate checks. Its source line joins the input to both teams’ ratings.</p></div>
    <div><a href="#strength">02 · Daily ratings</a><b>{before:,.2f} → {after:,.2f}</b>
    <p>Norway gained {change:.2f} points. Elo uses the opening ratings for every game that day. The gain affects forecasts from the next day onward.</p></div>
    <div><a href="#predictions">03 · Norway win</a><b>{chance["Elo"]:.2%} vs {chance["Last ten"]:.2%}</b>
    <p>Elo favoured Italy. Last ten favoured Norway. The venue baseline gave Norway {chance["Venue"]:.2%}. All three scored the same match.</p></div>
    </div>
    <a href="../results.html#milan">See the match and previous form →</a>
    <details><summary>View the SQL joining all three tables</summary>
    <pre>{query}</pre><p>Each row has one model’s prediction. The rating columns repeat for every model. Sum changes only at team and match level.</p></details></section>"""


def test_label(test):
    """Say what a dbt test checks. Its generated name is hard to read."""
    meta = test.get("test_metadata")
    if not meta:
        return test["name"].replace("_", " ")
    given = meta["kwargs"]
    column, rule = given.get("column_name"), meta["name"]
    details = given.get("arguments") or given
    if rule == "accepted_values":
        return f"{column} is one of {', '.join(map(str, details['values']))}"
    if rule == "relationships":
        target = details["to"].split("'")[1]
        return f"{column} exists in {target}"
    return f"{column} is {rule.replace('_', ' ')}"


def render(client):
    database = ROOT / "output/football.sqlite"
    if not database.exists():
        raise LocalError("Run ratings.py first")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        trace = match_trace(db)
    target = PRIVATE / "target"
    manifest = json.loads((target / "manifest.json").read_bytes())
    results = json.loads((target / "run_results.json").read_bytes())["results"]
    models = {
        k: v for k, v in manifest["nodes"].items() if v["resource_type"] == "model"
    }
    tests = {k: v for k, v in manifest["nodes"].items() if v["resource_type"] == "test"}
    if {r["unique_id"] for r in results if r["status"] in ("pass", "success")} != set(
        models
    ) | set(tests):
        raise LocalError("Run a full dbt build first. Every test must pass")
    job = next(iter(client.jobs.list(name="Football Ratings | " + SCHEMA)))
    run = next(iter(client.jobs.list_runs(job_id=job.job_id, expand_tasks=True)))
    if not run.state.result_state or run.state.result_state.value != "SUCCESS":
        raise LocalError("The latest job did not succeed")
    tasks = {
        t.task_key: t
        for t in run.tasks
        if t.state.result_state and t.state.result_state.value == "SUCCESS"
    }
    day = datetime.fromtimestamp(run.start_time / 1000, UTC).strftime(
        "%d %b %Y · %H:%M UTC"
    )
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Football Ratings | Pipeline and dbt catalogue</title>
<meta name="description" content="How {len(models)} dbt models and {len(tests)} tests turn match results into ratings and upsets in Databricks.">
{ICON}<style>{STYLE}</style>
<main><header><small>Football Ratings &nbsp; / &nbsp; Databricks Free Edition</small>
<h1>From scores to upsets</h1>
<a href="../index.html">Match archive</a> &nbsp; · &nbsp; <a href="../results.html">Model comparison</a> &nbsp; · &nbsp; <a href="../teams.html">Team histories</a> &nbsp; · &nbsp; <a href="#lineage">Lineage</a> &nbsp; · &nbsp; <a href="#models">Model directory</a></header>
{trace}
<section id="run"><small>Databricks Jobs API &nbsp; / &nbsp; {day}</small><h2>Successful run</h2>"""
    for i, (name, label) in enumerate(
        [
            ("clean", "Load Delta tables and check fixtures"),
            ("elo", "Replay daily Elo in Python"),
            ("publish", "Build and test analysis tables"),
        ],
        1,
    ):
        t = tasks[name]
        duration = round((t.end_time - t.start_time) / 1000)
        html += f'<div class="row"><code>0{i}</code><strong>{label}</strong>{duration} s <span class="pass">{escape(t.state.result_state.value)}</span></div>'
    html += f"""<p>Independent dbt build &nbsp; · &nbsp; {len(models)} models &nbsp; · &nbsp; {len(tests)} tests passed</p></section>
    <section id="lineage"><small>dbt manifest &nbsp; / &nbsp; selected dependencies</small><h2>How a match becomes an upset</h2>"""
    nodes = {**manifest["sources"], **models}

    def link(name):
        return f'<a href="#{escape(name)}"><code>{escape(name)}</code></a>'

    for name in [
        "stg_results",
        "int_matches",
        "strength",
        "matches",
        "upsets",
        "predictions",
        "evaluation",
    ]:
        node = next(n for n in models.values() if n["name"] == name)
        inputs = [nodes[k]["name"] for k in node["depends_on"]["nodes"]]
        if name == "strength":
            html += (
                '<div class="flow">'
                + link("int_matches")
                + " → Python replay → "
                + " ".join(
                    link(v["name"])
                    for v in manifest["sources"].values()
                    if v["source_name"] == "python"
                )
                + "</div>"
            )
        html += (
            '<div class="flow">'
            + " ".join(map(link, inputs))
            + " → "
            + link(name)
            + "</div>"
        )
    html += "<p>Each row shows inputs and output. Python connects the two dbt builds.</p></section><section id='models'><h2>Model directory</h2>"
    for key, node in sorted(nodes.items()):
        name = escape(node["name"])
        html += (
            f'<article id="{name}"><h3>{name}</h3><p>{escape(node["description"])}</p>'
        )
        for column in node["columns"].values():
            if column["description"]:
                html += f"<p><code>{escape(column['name'])}</code> · {escape(column['description'])}</p>"
        if key in models:
            parents = " ".join(
                link(nodes[x]["name"]) for x in node["depends_on"]["nodes"]
            )
            html += f"<p>Inputs &nbsp; {parents}</p>"
            checks = [
                escape(test_label(t))
                for t in tests.values()
                if key in t["depends_on"]["nodes"]
            ]
            if checks:
                html += "<p>Tests &nbsp; " + " · ".join(checks) + "</p>"
            html += (
                "<details><summary>View dbt SQL</summary><pre>"
                + escape("\n".join(node["raw_code"].splitlines()))
                + "</pre></details>"
            )
        html += "</article>"
    folder = ROOT / "docs/dbt"
    folder.mkdir(exist_ok=True)
    (folder / "index.html").write_text(
        html + "</section></main></html>\n", encoding="utf8", newline="\n"
    )
    print(len(models), "models", len(tests), "passing tests")
