import argparse
import csv
import math
import sqlite3
from collections import defaultdict, deque
from itertools import groupby, product
from shutil import copyfile
from urllib.error import URLError

VALID = "2010-01-01"
TEST = "2020-01-01"


def probabilities(gap, draw):
    # Davidson model. The draw weight multiplies the geometric mean.
    strength = 10 ** (gap / 400)
    weights = (strength, draw * math.sqrt(strength), 1)
    total = sum(weights)
    return tuple(x / total for x in weights)


def replay(days, settings, db=None):
    k, bonus, draw = settings
    rating = defaultdict(lambda: 1500.0)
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
                    (form[h].count(i) + form[a].count(2 - i) + 5 * base[i])
                    / (len(form[h]) + len(form[a]) + 5)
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
    grid = product((16, 32, 48), (40, 80, 120), (0.5, 0.7))
    trials = sorted((replay(days, s), s) for s in grid)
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
    from football.archive import build_archive
    from football.comparison import comparison
    from football.data import ROOT, load
    from football.profiles import draw_sheet, team_sheet
    from football.report import render
    from football.showcase import showcase

    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument(
        "--team",
        help="Export one team's history to output/team.csv and output/team.svg",
    )
    args = parser.parse_args()
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    db = sqlite3.connect(":memory:")
    try:
        counts = load(db, args.download)
    except (FileNotFoundError, URLError, TimeoutError, ValueError) as error:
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
    (ROOT / "draws.svg").write_text(draw_sheet(db), encoding="utf-8", newline="\n")

    (ROOT / "report.svg").write_text(render(db), encoding="utf-8", newline="\n")
    showcase(db, ROOT / "explore")
    build_archive(db, ROOT / "Upsets.html")
    # The static bundle includes the public catalogue when available.
    pages = out / "pages"
    pages.mkdir(exist_ok=True)
    demo = ROOT / "docs"
    demo.mkdir(exist_ok=True)
    if (demo / "dbt/index.html").is_file():
        (pages / "dbt").mkdir(exist_ok=True)
        copyfile(demo / "dbt/index.html", pages / "dbt/index.html")
    report = comparison(db)
    for folder in (pages, demo):
        (folder / "results.html").write_text(report, encoding="utf8", newline="\n")
        copyfile(ROOT / "Upsets.html", folder / "index.html")
    print("Open Upsets.html for the all-time match archive.")
    print("Reports: report.svg, draws.svg   |   Data: output/")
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
    ]:
        export(
            db.execute(f"SELECT * FROM {name} ORDER BY {order}"), out / f"{name}.csv"
        )
    db.close()


if __name__ == "__main__":
    main()
