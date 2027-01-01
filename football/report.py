"""Generate the README figure directly from the evaluated snapshot."""

from html import escape

from ratings import TEST

INK = "#121e47"
PAPER = "#faf4e4"
BLUE = "#2043ae"
GOLD = "#ffda55"
RUST = "#c83016"
MUTED = "#505770"
RULE = "#c9c6b8"


class Figure:
    def __init__(self, title, description):
        self.svg = [
            '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1240" viewBox="0 0 1200 1240" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="desc">{escape(description)}</desc>',
            '<g font-family="Segoe UI, Arial, sans-serif">',
        ]

    def rect(self, x, y, w, h, c):
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')

    def text(self, x, y, value, size=20, c=INK, bold=400, anchor="start"):
        self.svg.append(
            f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}">{escape(str(value))}</text>'
        )

    def line(self, points, color, width=2):
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        self.svg.append(
            f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>'
        )

    def dot(self, x, y, c, r=6):
        self.svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')

    def label(self, x, y, value):
        self.text(x, y, value, 17, BLUE, 700)

    def finish(self):
        return "\n".join([*self.svg, "</g></svg>", ""])


def render(db):
    rows = db.execute(
        "SELECT segment,model,games,correct,accuracy,log_loss FROM breakdown"
    )
    data = {
        (segment, model): (n, hits, acc, loss)
        for segment, model, n, hits, acc, loss in rows
    }
    years = sorted({s for s, _ in data if s.isdigit()})
    models = ["Elo", "Last ten", "Venue"]
    colors = [BLUE, RUST, MUTED]
    n, hits, acc, _ = data["Overall", "Elo"]
    games, start, end = db.execute(
        "SELECT count(*),min(date),max(date) FROM matches"
    ).fetchone()
    fig = Figure(
        "Football Ratings | Out-of-sample evaluation",
        f"Elo predicted {hits} of {n} outcomes correctly. Annual log loss, Norway ratings and World Cup surprises.",
    )
    rect, text, line, dot, label = fig.rect, fig.text, fig.line, fig.dot, fig.label

    rect(0, 0, 1200, 1240, PAPER)
    rect(0, 0, 1200, 230, INK)
    rect(0, 0, 12, 230, GOLD)
    text(54, 48, "FOOTBALL RATINGS     /     MEN’S INTERNATIONALS", 18, GOLD, 700)
    text(50, 127, "Can Elo beat recent form?", 53, PAPER, 700)
    text(
        54,
        187,
        f"{games:,} matches    /    {start[:4]}–{end[:4]}    /    Tested on {n:,} matches since {TEST[:4]}",
        22,
        PAPER,
    )
    rect(828, 40, 2, 150, "#536086")
    text(1138, 123, f"{acc:.2%}", 74, GOLD, 700, "end")
    text(1135, 170, f"{hits:,} correct outcomes", 22, PAPER, 400, "end")

    label(54, 280, "01    /    LOG LOSS BY YEAR     ·     LOWER IS BETTER")
    label(797, 280, "ALL TEST MATCHES")
    for tick in range(80, 111, 10):
        y = 570 - (tick - 80) * 7.5
        text(54, y + 6, f"{tick / 100:.2f}", 17, MUTED)
        rect(112, y, 606, 1, RULE)
    step = 600 // max(1, len(years) - 1)
    for i, year in enumerate(years):
        text(115 + i * step, 608, year, 17, MUTED, 600, "middle")
    for i, model in enumerate(models):
        points = [
            (115 + j * step, 570 - (data[year, model][3] - 0.8) * 750)
            for j, year in enumerate(years)
        ]
        line(points, colors[i], 5 if i == 0 else 3)
        for x, y in points:
            dot(x, y, colors[i])
        _, correct, accuracy, loss = data["Overall", model]
        y = 350 + i * 91
        rect(797, y - 18, 11, 20, colors[i])
        text(821, y, model, 23, colors[i], 700)
        text(1144, y, f"{loss:.4f}", 25, INK, 700, "end")
        text(821, y + 32, f"{correct:,} correct   /   {accuracy:.2%}", 19, MUTED)
    gain = hits - data["Overall", "Last ten"][1]
    text(797, 610, f"{gain:+,} correct vs. last ten", 23, BLUE, 700)
    rect(54, 650, 1090, 1, RULE)

    label(54, 696, "02    /    NORWAY     ·     END-OF-DAY ELO")
    norway = db.execute(
        """SELECT DISTINCT date, day_end FROM team_history
      WHERE team='Norway' AND date>=? ORDER BY date""",
        (TEST,),
    ).fetchall()
    from datetime import date

    origin = date.fromisoformat(TEST)

    def xpos(d):
        return (
            117 + 602 * (d - origin).days / (date(int(end[:4]) + 1, 1, 1) - origin).days
        )

    floor = int(min(r for _, r in norway) // 100) * 100
    ceiling = int(max(r for _, r in norway) // 100 + 1) * 100

    def ypos(r):
        return 900 - 155 * (r - floor) / (ceiling - floor)

    for r in range(floor, ceiling + 1, 100):
        text(54, ypos(r) + 6, r, 17, MUTED)
        rect(117, ypos(r), 602, 1, RULE)
    for year in range(origin.year, int(end[:4]) + 1, 2):
        text(xpos(date(year, 1, 1)), 933, year, 17, MUTED, 600, "middle")
    points = [(xpos(date.fromisoformat(d)), ypos(r)) for d, r in norway]
    line(points, BLUE, 4)
    dot(*points[-1], RUST, 7)
    label(797, 696, "THE DRAW BLIND SPOT")
    pred, obs, chosen = db.execute("""SELECT avg(p_draw),avg(actual=1),
        sum(p_draw>p_home AND p_draw>=p_away) FROM forecasts WHERE model='Elo'""").fetchone()
    for i, (name, v) in enumerate(
        [("Average forecast", pred), ("Actual draw rate", obs)]
    ):
        y = 754 + i * 74
        text(797, y, name, 19)
        text(1144, y, f"{v:.1%}", 21, INK, 700, "end")
        rect(797, y + 14, 347, 11, RULE)
        rect(797, y + 14, 347 * min(v, 0.30) / 0.30, 11, [BLUE, RUST][i])
    text(797, 903, f"Draws ranked first in {chosen:,} matches.", 19, INK, 600)
    text(797, 933, "Bars use a 0–30% scale.", 17, MUTED)

    rect(0, 978, 1200, 262, INK)
    text(
        54,
        1024,
        "03    /    WORLD CUP 2026     ·     LEAST LIKELY OUTCOMES",
        17,
        GOLD,
        700,
    )
    text(1145, 1024, "PRE-MATCH PROBABILITY", 17, GOLD, 700, "end")
    for i, (d, h, hg, ag, a, p) in enumerate(
        db.execute("""SELECT date,home,hg,ag,away,observed_p
        FROM surprises WHERE tournament='FIFA World Cup' AND date LIKE '2026-%'
        ORDER BY observed_p,line LIMIT 3""")
    ):
        y = 1075 + 44 * i
        text(54, y, d, 19, PAPER)
        text(248, y, h, 22, PAPER, 600)
        text(500, y, f"{hg} – {ag}", 22, GOLD, 700, "middle")
        text(588, y, a, 22, PAPER, 600)
        text(1145, y, f"{p:.2%}", 22, PAPER, 700, "end")
    text(54, 1211, "Source   /   martj42/international_results   ·   CC0", 17, GOLD)
    text(
        1145,
        1211,
        "Win, draw or loss after extra time   /   Shootouts excluded",
        17,
        PAPER,
        400,
        "end",
    )
    return fig.finish()
