"""Compare the local SQLite report and Delta results without uploading local output."""

import math
import sqlite3
from contextlib import closing

from ratings import MATCHES
from warehouse import ROOT, SCHEMA, LocalError, select_warehouse

TOLERANCE = 1e-9
CHECKS = [
    ("raw results", "select count(*) from results", 50093),
    ("matches", "select count(*) from matches", MATCHES),
    ("excluded", "select count(*) from issues where source='results'", 2),
    ("upsets", "select count(*) from upsets", 9678),
    (
        "World Cup 2026",
        "select count(*) from upsets where tournament='FIFA World Cup' and cast(date as string) like '2026-%'",
        13,
    ),
    (
        "holdout",
        "select games from breakdown where segment='Overall' and model='Elo'",
        6717,
    ),
    (
        "Elo",
        "select correct from breakdown where segment='Overall' and model='Elo'",
        4069,
    ),
    (
        "Last ten",
        "select correct from breakdown where segment='Overall' and model='Last ten'",
        3563,
    ),
    (
        "log loss",
        "select round(log_loss,4) from breakdown where segment='Overall' and model='Elo'",
        0.8713,
    ),
]


def differences(local, remote, label="rating"):
    expected = {(line, team): values for line, team, *values in local}
    errors = 0
    maximum = 0.0
    total = 0
    for line, team, *values in remote:
        total += 1
        target = expected.pop((line, team), None)
        if target is None or any(
            x is None or not math.isfinite(x) for x in (*target, *values)
        ):
            errors += 1
            continue
        delta = max(abs(a - b) for a, b in zip(target, values, strict=True))
        maximum = max(delta, maximum)
        if delta > TOLERANCE:
            if errors < 5:
                print(f"Different {label} at source line", line, team, delta)
            errors += 1
    return total, errors + len(expected), maximum


def compare(client):
    from databricks import sql

    wh = select_warehouse(client)
    path = ROOT / "output/football.sqlite"
    if not path.exists():
        raise LocalError("Run ratings.py first")
    with (
        closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db,
        sql.connect(
            server_hostname=client.config.host.removeprefix("https://").rstrip("/"),
            http_path=f"/sql/1.0/warehouses/{wh.id}",
            access_token=client.config.authenticate()["Authorization"].split(" ", 1)[1],
            catalog="workspace",
            schema=SCHEMA,
        ) as conn,
        conn.cursor() as cursor,
    ):
        failures = 0
        print("Check | SQLite | Databricks | expected")
        for label, query, expected in CHECKS:
            local = db.execute(query.replace("as string", "as text")).fetchone()[0]
            remote = (
                query.replace("from results", "from raw_results")
                .replace("from issues", "from int_issues")
                .replace("from breakdown", "from evaluation")
            )
            cursor.execute(remote)
            actual = cursor.fetchone()[0]
            print(label, local, actual, expected, sep=" | ")
            failures += int(not local == actual == expected)
        query = "select source,line,reason from issues order by source,line"
        cursor.execute(query.replace("from issues", "from int_issues"))
        issues = [tuple(row) for row in cursor.fetchall()]
        lines = [line for source, line, _ in issues if source == "results"]
        print("Excluded lines", lines)
        failures += int(lines != [9650, 9651] or issues != db.execute(query).fetchall())
        query = "select line,team,before,change,day_end from history"
        cursor.execute(query.replace("from history", "from strength"))
        total, errors, maximum = differences(db.execute(query), cursor.fetchall())
        print(
            "Team rows", total, "differences", errors, "maximum absolute error", maximum
        )
        # Key each forecast by match and model. The actual result must agree too.
        query = "select line,model,actual,p_home,p_draw,p_away from forecasts"
        cursor.execute(query.replace("from forecasts", "from predictions"))
        forecasts, wrong, maximum = differences(
            db.execute(query), cursor.fetchall(), "forecast"
        )
        print("Forecasts", forecasts, "differences", wrong, "maximum error", maximum)
        if (total, forecasts) != (100182, 20151) or failures or errors or wrong:
            raise LocalError("The two systems do not agree. See the lines above")
