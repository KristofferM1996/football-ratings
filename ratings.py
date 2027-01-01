import argparse
import csv
import math
import sqlite3
from collections import defaultdict, deque
from itertools import groupby, product
from shutil import copyfile

# The model's settings in one place. Databricks runs this same file.
VALID = "2010-01-01"  # settings are chosen from here
TEST = "2020-01-01"  # and measured from here
START = 1500.0
GRID = tuple(product((16, 32, 48), (40, 80, 120), (0.5, 0.7)))  # K, home bonus, draw
PRIOR_GAMES = 5  # made-up games that steady the last-ten model
MATCHES = 50091  # accepted rows in the pinned source


def probabilities(gap, draw):
    # Davidson model. The draw weight multiplies the geometric mean.
    strength = 10 ** (gap / 400)
    weights = (strength, draw * math.sqrt(strength), 1)
    total = sum(weights)
    return tuple(x / total for x in weights)


def replay(days, settings, db=None):
    k, bonus, draw = settings
    rating = defaultdict(lambda: START)
    form = defaultdict(lambda: deque(maxlen=10))
    counts = [[1, 1, 1], [1, 1, 1]]
    losses = []
    for date, games in days:
        if db is None and date >= TEST:
            break
        changes = defaultdict(float)
        entries = []
        for line, h, a, neutral, y in games:
            p = probabilities(rating[h] - rating[a] + (0 if neutral else bonus), draw)
            delta = k * ((1 - y / 2) - (p[0] + p[1] / 2))
            changes[h] += delta
            changes[a] -= delta
            if db is None:
                if date >= VALID:
                    losses.append(-math.log(p[y]))
                continue
            entries.extend([(line, h, rating[h], delta), (line, a, rating[a], -delta)])
            if date >= TEST:
                c = counts[neutral]
                base = [v / sum(c) for v in c]
                recent = [
                    (form[h].count(i) + form[a].count(2 - i) + PRIOR_GAMES * base[i])
                    / (len(form[h]) + len(form[a]) + PRIOR_GAMES)
                    for i in range(3)
                ]
                db.executemany(
                    "INSERT INTO forecasts VALUES (?,?,?,?,?,?)",
                    [
                        (line, name, y, *pred)
                        for name, pred in [
                            ("Elo", p),
                            ("Venue", base),
                            ("Last ten", recent),
                        ]
                    ],
                )
        for team, diff in changes.items():
            rating[team] += diff
        if db is not None:
            db.executemany(
                "INSERT INTO history VALUES (?,?,?,?,?)",
                [(*entry, rating[entry[1]]) for entry in entries],
            )
            for _, h, a, neutral, y in games:
                counts[neutral][y] += 1
                form[h].append(y)
                form[a].append(2 - y)
    if db is None:
        return sum(losses) / len(losses)


def select_and_replay(db):
    rows = db.execute("""SELECT date,line,home,away,neutral,
        CASE WHEN hg>ag THEN 0 WHEN hg=ag THEN 1 ELSE 2 END
        FROM matches ORDER BY date,line""")
    days = [
        (date, [r[1:] for r in games]) for date, games in groupby(rows, lambda r: r[0])
    ]
    trials = sorted((replay(days, s), s) for s in GRID)
    db.execute("CREATE TABLE validation(loss REAL,k INTEGER,bonus INTEGER,draw REAL)")
    db.executemany(
        "INSERT INTO validation VALUES (?,?,?,?)", [(v, *s) for v, s in trials]
    )
    replay(days, trials[0][1], db)
    return trials[0]


def run(db):
    from football.data import ROOT
    from football.uncertainty import compare

    best = select_and_replay(db)
    db.execute("""CREATE VIEW metrics AS SELECT model,count(*) games,
         avg(loss) log_loss,avg(hit) accuracy FROM scores GROUP BY model""")
    db.executescript((ROOT / "sql" / "analysis.sql").read_text(encoding="utf-8"))
    db.executescript((ROOT / "sql" / "confidence.sql").read_text(encoding="utf-8"))
    db.executescript((ROOT / "sql" / "draws.sql").read_text(encoding="utf-8"))
    db.executescript((ROOT / "sql" / "archive.sql").read_text(encoding="utf-8"))
    compare(db)
    return best


def export(rows, path):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([col[0] for col in rows.description])
        writer.writerows(rows)


def main():
    from football.archive import archive_page
    from football.comparison import comparison
    from football.data import ROOT, load
    from football.profiles import draw_sheet, team_sheet
    from football.report import render
    from football.showcase import showcase
    from football.teams import teams_page

    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument(
        "--team",
        help="Export one team's history to output/team.csv and output/team.svg",
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Also update the files in Git: docs/, explore/, report.svg and draws.svg",
    )
    args = parser.parse_args()
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    db = sqlite3.connect(":memory:")
    try:
        counts = load(db, args.download)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    team = None
    if args.team:
        teams = {t.casefold(): t for (t,) in db.execute("SELECT team FROM teams")}
        team = teams.get(args.team.strip().casefold())
        if not team:
            parser.error("Unknown team. Use a name from output/ratings.csv.")
    print(f"Loaded {counts['results']:,} results. Evaluating 18 settings...")
    loss, (k, bonus, draw) = run(db)
    print(f"Validation 2010-19   loss {loss:.4f}   K {k}   home +{bonus}   draw {draw}")
    print("Test 2020-26     Games   Accuracy   Log loss    Brier")
    for name, n, acc, ll, bs in db.execute(
        "SELECT model,games,accuracy,log_loss,brier_score FROM breakdown WHERE segment='Overall' ORDER BY log_loss"
    ):
        print(f"{name:<15} {n:>6,} {acc:>10.2%} {ll:>10.4f} {bs:>8.4f}")
    print("Exploratory draw adjustment | same historical period")
    for name, loss, correct, draws, picked in db.execute(
        "SELECT model,log_loss,correct,correct_draws,picked FROM draw_summary WHERE period='Overall' ORDER BY model"
    ):
        print(
            f"{name:<12} loss {loss:.5f}   correct {correct:,}   draws {draws}/{picked} picked correctly"
            if picked
            else f"{name:<12} loss {loss:.5f}   correct {correct:,}   no draws picked"
        )
    if team:
        rows = db.execute(
            "SELECT * FROM team_history WHERE team=? ORDER BY date,line", (team,)
        )
        export(rows, out / "team.csv")
        print(f"{team} | five least likely outcomes in the test period")
        for date, home, hg, ag, away, prob in db.execute(
            "SELECT date,home,hg,ag,away,observed_p FROM surprises WHERE home=? OR away=? ORDER BY observed_p,line LIMIT 5",
            (team, team),
        ):
            print(f"{date}  {home} {hg}-{ag} {away}  {prob:.1%}")
        (out / "team.svg").write_text(
            team_sheet(db, team), encoding="utf-8", newline="\n"
        )
    pages = {
        "index.html": archive_page(db),
        "results.html": comparison(db),
        "teams.html": teams_page(db),
    }
    figures = {"report.svg": render(db), "draws.svg": draw_sheet(db)}
    # Only --publish touches files that are in Git.
    targets = [(out / "pages", out, out / "explore")]
    if args.publish:
        targets.append((ROOT / "docs", ROOT, ROOT / "explore"))
    for site, root, tables in targets:
        site.mkdir(exist_ok=True)
        for name, html in pages.items():
            (site / name).write_text(html, encoding="utf-8", newline="\n")
        for name, svg in figures.items():
            (root / name).write_text(svg, encoding="utf-8", newline="\n")
        showcase(db, tables)
    catalogue = ROOT / "docs/dbt/index.html"
    if catalogue.is_file():
        (out / "pages/dbt").mkdir(exist_ok=True)
        copyfile(catalogue, out / "pages/dbt/index.html")
    print("Open output/pages/index.html to see the pages.")
    print("Figures and tables are in output/.")
    db.commit()
    with sqlite3.connect(out / "football.sqlite") as dest:
        db.backup(dest)
    dest.close()
    for name, order in [
        ("draw_summary", "period,model"),
        ("draw_replay", "date,line"),
        ("draw_trials", "prior"),
        ("uncertainty", "reference"),
        ("breakdown", "segment,log_loss"),
        ("confidence_bands", "lower_pct"),
        ("calibration", "model,outcome,lower_pct"),
        ("upsets", "rank"),
        ("surprises", "observed_p,line"),
        ("audit", "source,line"),
        ("paired", "baseline"),
        ("completeness", "source,field"),
        ("ratings", "elo DESC,team"),
        ("history", "line,team"),
        ("issues", "source,line"),
        ("metrics", "log_loss"),
        ("forecasts", "line,model"),
        ("validation", "loss,k,bonus,draw"),
        ("matches", "date,line"),
        ("multiple_games", "date,team"),
        ("possible_repeats", "date,line"),
    ]:
        export(
            db.execute(f"SELECT * FROM {name} ORDER BY {order}"), out / f"{name}.csv"
        )
    db.close()


if __name__ == "__main__":
    main()
