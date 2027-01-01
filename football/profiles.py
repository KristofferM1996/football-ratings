"""Self-contained figures for one national team and the draw experiment."""

from datetime import date
from math import ceil, floor

from football.report import BLUE, GOLD, INK, MUTED, PAPER, RULE, RUST, Figure
from ratings import TEST


def team_sheet(db, team):
    rows = db.execute(
        """SELECT date,day_end,goals_for,goals_against,opponent,
        CASE WHEN goals_for>goals_against THEN p_win
             WHEN goals_for=goals_against THEN p_draw ELSE p_loss END
        FROM team_history WHERE team=? ORDER BY date,line""",
        (team,),
    ).fetchall()
    if not rows:
        raise ValueError("Unknown team")
    series = {date.fromisoformat(d): elo for d, elo, *_ in rows}
    first, last = min(series), max(series)
    peak = max(series, key=series.get)
    wins = sum(h > a for _, _, h, a, *_ in rows)
    draws = sum(h == a for _, _, h, a, *_ in rows)
    fig = Figure(
        f"{team} | Football Ratings",
        f"{len(rows)} matches. Peak rating {series[peak]:.1f} on {peak}.",
    )
    t, r = fig.text, fig.rect
    r(0, 0, 1200, 1240, PAPER)
    r(0, 0, 1200, 252, INK)
    t(54, 51, "FOOTBALL RATINGS     /     NATIONAL TEAM PROFILE", 18, GOLD, 700)
    t(50, 147, team, min(79, 1200 // len(team)), PAPER, 700)
    t(
        54,
        210,
        f"{first:%d %b %Y}   –   {last:%d %b %Y}     /     {len(rows):,} matches",
        22,
        PAPER,
    )
    t(1145, 72, "LAST RATING", 18, GOLD, 700, "end")
    t(1145, 151, f"{series[last]:,.1f}", 61, PAPER, 700, "end")
    t(1145, 210, "Men’s internationals", 22, GOLD, 400, "end")

    fig.label(54, 318, "01    /    ELO THROUGH TIME")
    t(1145, 318, f"Peak   {series[peak]:,.1f}   /   {peak}", 20, RUST, 700, "end")
    step = max(25, ceil((max(series.values()) - min(series.values())) / 100) * 25)
    lo = floor(min(series.values()) / step) * step
    hi = max(lo + step, ceil(max(series.values()) / step) * step)

    def x(d):
        return 130 + 990 * (d - first).days / max(1, (last - first).days)

    def y(v):
        return 614 - 240 * (v - lo) / (hi - lo)

    for mark in range(lo, hi + 1, step):
        t(54, y(mark) + 6, mark, 18, MUTED)
        r(129, y(mark), 993, 1, RULE)
    for year in sorted(
        {
            round(
                first.year
                + i * (last.year - first.year) / min(5, max(1, last.year - first.year))
            )
            for i in range(min(5, last.year - first.year) + 1)
        }
    ):
        when = (
            first
            if year == first.year
            else last
            if year == last.year
            else date(year, 7, 1)
        )
        t(x(when), 652, year, 18, MUTED, 600, "middle")
    pts = [(x(d), y(v)) for d, v in series.items()]
    if len(pts) > 1:
        fig.line(pts, BLUE, 3)
    fig.dot(*pts[-1], BLUE, 6)
    fig.dot(x(peak), y(series[peak]), RUST, 8)
    fig.label(54, 724, "02    /    ALL-TIME RECORD")
    offset = 54
    for i, (label, count, color) in enumerate(
        [
            ("Wins", wins, BLUE),
            ("Draws", draws, MUTED),
            ("Losses", len(rows) - wins - draws, RUST),
        ]
    ):
        width = 1090 * count / len(rows)
        r(offset, 754, width, 17, color)
        offset += width
        t(
            54 + 370 * i,
            823,
            f"{label}    {count:,}   /   {count / len(rows):.1%}",
            23,
            color,
            700,
        )
    r(0, 887, 1200, 353, INK)
    t(54, 942, f"03    /    LEAST LIKELY RESULTS SINCE {TEST[:4]}", 18, GOLD, 700)
    t(1145, 942, "ELO PROBABILITY", 18, GOLD, 700, "end")
    tests = sorted(
        [row for row in rows if row[-1] is not None], key=lambda row: row[-1]
    )
    if not tests:
        t(54, 1032, "No matches in the evaluation window.", 24, PAPER)
    for i, (d, _, gf, ga, opp, p) in enumerate(tests[:3]):
        row_y = 1008 + i * 53
        t(54, row_y, d, 21, PAPER)
        t(255, row_y, f"{gf} – {ga}", 23, GOLD, 700)
        t(402, row_y, f"vs  {opp}", 23, PAPER, 600)
        t(1145, row_y, f"{p:.2%}", 23, PAPER, 700, "end")
    t(54, 1197, "Source   /   martj42/international_results   ·   CC0", 17, GOLD)
    t(1145, 1197, "Team score first   /   Shootouts excluded", 17, PAPER, 400, "end")
    return fig.finish()


def draw_sheet(db):
    fig = Figure(
        "Football Ratings | Draws",
        "A paired retrospective comparison using the original Elo and an adaptive draw probability.",
    )
    t, r = fig.text, fig.rect
    points = db.execute("""SELECT a.period,e.log_loss-a.log_loss
        FROM draw_summary a JOIN draw_summary e USING(period)
        WHERE a.model='Adaptive' AND e.model='Elo' AND a.period<>'Overall'
        ORDER BY a.period""").fetchall()
    gain, low, high = db.execute(
        "SELECT loss_reduction,low,high FROM uncertainty WHERE reference='Elo'"
    ).fetchone()
    games, chosen, hits, correct, old = (
        db.execute("""SELECT a.games,a.picked,a.correct_draws,a.correct,e.correct
        FROM draw_summary a JOIN draw_summary e USING(period)
        WHERE a.model='Adaptive' AND e.model='Elo' AND a.period='Overall'""").fetchone()
    )
    r(0, 0, 1200, 1240, PAPER)
    r(0, 0, 1200, 228, INK)
    t(
        54,
        52,
        f"FOOTBALL RATINGS     /     MODEL REVIEW     /     {points[0][0]}–{points[-1][0]}",
        18,
        GOLD,
        700,
    )
    t(51, 132, "What changes when draws can win?", 51, PAPER, 700)
    t(
        54,
        190,
        f"{games:,} matches    /    {chosen} draws picked    /    {hits} correct draws    /    {correct - old:+} correct outcomes overall",
        23,
        GOLD,
    )
    fig.label(54, 294, "01    /    CHANGE IN LOG LOSS BY YEAR")
    t(1145, 294, "Positive values favour the adjustment", 19, MUTED, 400, "end")
    for i, (year, delta) in enumerate(points):
        x = 138 + 918 // max(1, len(points) - 1) * i
        # Round only the SVG geometry to avoid platform-specific float noise.
        dy = round(delta * 18200, 2)
        r(x - 43, 472 - max(0, dy), 86, abs(dy), BLUE if dy >= 0 else RUST)
        t(
            x,
            472 - dy + (-14 if dy >= 0 else 28),
            f"{delta:+.4f}",
            19,
            BLUE if dy >= 0 else RUST,
            700,
            "middle",
        )
        t(x, 644, year, 20, INK, 600, "middle")
    r(54, 471, 1090, 2, MUTED)
    t(
        54,
        703,
        f"Mean reduction   {gain:.5f}      /      95% interval   {low:.5f} to {high:.5f}",
        23,
        INK,
        700,
    )
    t(
        54,
        742,
        "5,000 paired monthly resamples. This period was already examined during development.",
        20,
        MUTED,
    )
    r(54, 783, 1090, 1, RULE)
    fig.label(
        54,
        837,
        "02    /    A CLOSE CALL     ·     FINLAND  0 – 0  WALES     /     1 SEP 2021",
    )
    row = db.execute("""SELECT p_home,original,p_away,home_p,revised,away_p,previous_games,previous_draws
        FROM draw_replay r JOIN matches m USING(line) JOIN forecasts f USING(line)
        WHERE r.date='2021-09-01' AND home='Finland' AND away='Wales' AND f.model='Elo'""").fetchone()
    for i, label in enumerate(["Finland", "Draw", "Wales"]):
        t(476 + 245 * i, 904, label, 21, MUTED, 600, "middle")
    for i, model in enumerate(["Original Elo", "Adjusted Elo"]):
        values = row[3 * i : 3 * i + 3]
        y = 959 + 63 * i
        t(54, y, model, 24, INK, 600)
        for j, v in enumerate(values):
            x = 476 + 245 * j
            if v == max(values):
                r(x - 92, y - 34, 184, 48, GOLD)
            t(x, y, f"{v:.2%}", 25, INK, 700, "middle")
    t(
        54,
        1095,
        f"{row[7]} of {row[6]} comparable matches had ended level. That history tipped the forecast toward a draw.",
        20,
        MUTED,
    )
    r(0, 1149, 1200, 91, INK)
    t(54, 1202, "Source   /   martj42/international_results   ·   CC0", 17, GOLD)
    t(
        1145,
        1202,
        "Exploratory comparison   /   Original Elo retained",
        18,
        PAPER,
        600,
        "end",
    )
    return fig.finish()
