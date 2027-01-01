"""Build an offline, fixture-level audit of the two competing forecasts."""

import json
import re
from html import escape
from pathlib import Path

from football.milan import feature

WORDS = "no one two three four five six seven eight nine".split()
MINUS = "\u2212"
TWO_GAMES = ("Saint Kitts and Nevis", "2025-05-25")


def word(n):
    return WORDS[n] if n < len(WORDS) else f"{n:,}"


def two_games(db):
    rows = db.execute(
        """SELECT opponent,goals_for,goals_against,before,change,day_end
        FROM team_history WHERE team=? AND date=? ORDER BY line""",
        TWO_GAMES,
    ).fetchall()
    games = " and ".join(f"{gf}–{ga} against {escape(o)}" for o, gf, ga, *_ in rows)
    table = "\n".join(
        f"<tr><td>{escape(o)}</td><td>{before:,.2f}</td>"
        f"<td>{change:+.2f}</td><td>{end:,.2f}</td></tr>".replace("-", MINUS)
        for o, _, _, before, change, end in rows
    )
    return games, table


def figures(db):
    """Every number in the text, so that the page follows the data."""
    games, draws, first, last = db.execute("""SELECT count(*),sum(actual=1),
        min(substr(date,1,4)),max(substr(date,3,2)) FROM predictions
        WHERE model='Elo'""").fetchone()
    elo_only, form_only = db.execute(
        "SELECT elo_only,baseline_only FROM paired WHERE baseline='Last ten'"
    ).fetchone()
    reduction, low, high, months = db.execute("""SELECT loss_reduction,low,high,months
        FROM uncertainty WHERE reference='Last ten'""").fetchone()
    n, won, drew, lost, expected = db.execute("""SELECT games,wins,draws,defeats,
        expected_wins FROM confidence_bands WHERE lower_pct=90""").fetchone()
    defeat = f"{word(lost).capitalize()} lost."
    if lost == 1:
        favourite, winner, chance = db.execute("""SELECT favourite,
            CASE WHEN favourite=home THEN away ELSE home END,observed_p
            FROM favourite_checks WHERE lower_pct=90 AND NOT hit AND actual<>1""").fetchone()
        defeat = (
            f"{escape(favourite)} was the only one to lose. Elo gave {escape(winner)} "
            f"a {chance:.2%} chance of winning that game."
        )
    over, under, bands = db.execute("""SELECT sum(observed>predicted),
        sum(observed<predicted),count(*) FROM confidence_bands""").fetchone()
    day_games, day_rows = two_games(db)
    return {
        "span": f"{first}–{last}",
        "games": f"{games:,}",
        "all_games": f"{db.execute('SELECT count(*) FROM matches').fetchone()[0]:,}",
        "draws": f"{draws:,}",
        "draw_weight": db.execute(
            "SELECT draw FROM validation ORDER BY loss,k,bonus,draw LIMIT 1"
        ).fetchone()[0],
        "elo_only": elo_only,
        "form_only": form_only,
        "net": elo_only - form_only,
        "strong": n,
        "strong_wins": won,
        "strong_draws": drew,
        "strong_draws_word": word(drew),
        "strong_losses": lost,
        "misses_word": word(drew + lost),
        "expected": f"{expected:.1f}",
        "defeat": defeat,
        "over": word(over),
        "under": word(under),
        "bands": word(bands),
        "reduction": f"{reduction:.4f}",
        "low": f"{low:.4f}",
        "high": f"{high:.4f}",
        "months": months,
        "day_games": day_games,
        "day_rows": day_rows,
    }


def fill(template, values):
    """Replace {{name}}. An unknown name is an error, not an empty space."""
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m[1]]), template)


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
    template = fill(template, figures(db))
    template = template.replace("<!--MILAN-->", feature(db))
    # Windows and Linux can differ in the last decimals. Seven are plenty here.
    rows = [(*r[:7], *(round(p, 7) for p in r[7:13]), r[13]) for r in rows]
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    bands = db.execute(
        "SELECT lower_pct,games,predicted,observed FROM confidence_bands ORDER BY lower_pct"
    ).fetchall()
    bands = [(lower, n, round(p, 7), round(won, 7)) for lower, n, p, won in bands]
    template = template.replace("/*BANDS*/", json.dumps(bands))
    return template.replace("/*FIXTURES*/", payload.replace("<", "\\u003c"))
