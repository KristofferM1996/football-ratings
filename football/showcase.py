"""Generate GitHub-readable tables and a linked cover from the local replay."""

import csv
from html import escape

from football.milan import programme
from football.poster import art
from football.profiles import team_sheet

# GitHub's table preview stops at 512 KB. Leave room for line-ending changes.
TABLES = {
    "all": ("1", ()),
    "world-cup": ("tournament=?", ("FIFA World Cup",)),
    "world-cup-2026": ("tournament=? AND date LIKE '2026-%'", ("FIFA World Cup",)),
    "euro": ("tournament=?", ("UEFA Euro",)),
    "norway": ("winner=?", ("Norway",)),
}


def cover(db):
    home, hg, ag, away, chance, day, cup = db.execute(
        "SELECT home,hg,ag,away,observed_p,date,tournament FROM upsets WHERE rank=1"
    ).fetchone()
    winner = home if hg > ag else away
    total = db.execute("SELECT count(*) FROM upsets").fetchone()[0]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="387" viewBox="0 0 1200 387" role="img" aria-labelledby="title">
<title id="title">{escape(home)} {hg}–{ag} {escape(away)}. {escape(winner)} had a {chance:.2%} chance of winning.</title>
<rect width="1200" height="387" fill="#faf4e4"/>
{art()}
<g fill="#121e47" font-family="Arial, sans-serif" font-weight="700">
<g font-family="Impact,Arial Black,Arial,sans-serif" transform="skewX(-8)" font-size="78">
<text x="52" y="99" textLength="459" lengthAdjust="spacingAndGlyphs">THE <tspan fill="#d93318">UPSET</tspan></text>
<text x="52" y="182" textLength="392" lengthAdjust="spacingAndGlyphs">ARCHIVE</text></g>
<rect x="33" y="211" width="349" height="56"/>
<rect x="29" y="207" width="349" height="56" fill="#ffda55" stroke="#121e47" stroke-width="2"/>
<text x="48" y="243" font-size="23">Browse all {total:,} upsets</text>
<path d="M319 235H352 M340 224L352 235L340 246" fill="none" stroke="#121e47" stroke-width="3"/>
<rect y="290" width="1200" height="97"/>
<g fill="#faf4e4">
<text x="31" y="327" font-family="Courier New,monospace" font-size="18">#001    /    {day}</text>
<text x="31" y="358" font-family="Georgia,serif" font-style="italic" font-size="19">{escape(cup)}</text>
<text x="626" y="350" text-anchor="middle" font-size="32">{escape(home)}  {hg}–{ag}  {escape(away)}</text>
<text x="1060" y="341" text-anchor="middle" font-size="38" fill="#ffda55">{chance:.2%}</text>
<text x="1060" y="367" text-anchor="middle" font-size="17">{escape(winner)} win</text></g></g></svg>
"""


def showcase(db, folder):
    folder.mkdir(exist_ok=True)
    with (folder / "favourites.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "Source line",
                "Date",
                "Home",
                "Home goals",
                "Away goals",
                "Away",
                "Favourite",
                "Win probability",
                "Draw probability",
                "Outcome",
            ]
        )
        for *fields, win, draw, result in db.execute("""
            SELECT line,date,home,hg,ag,away,favourite,confidence,p_draw,
                   CASE WHEN hit THEN 'Win' WHEN actual=1 THEN 'Draw' ELSE 'Defeat' END
            FROM favourite_checks WHERE confidence>=0.9 ORDER BY date,line
        """):
            writer.writerow([*fields, f"{win:.8f}", f"{draw:.8f}", result])
    for name, (where, args) in TABLES.items():
        path = folder / f"{name}.csv"
        rows = db.execute(
            f"""SELECT rank,date,winner,
            CASE WHEN hg>ag THEN hg||'–'||ag ELSE ag||'–'||hg END,
            CASE WHEN hg>ag THEN away ELSE home END,observed_p
            FROM upsets WHERE {where} ORDER BY rank""",
            args,
        )
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(
                ["Global rank", "Date", "Winner", "Score", "Opponent", "Win chance"]
            )
            for *fields, p in rows:
                writer.writerow([*fields, f"{p:.2%}"])
        if path.stat().st_size > 500_000:
            raise ValueError(f"{path.name} exceeds the GitHub table preview budget")
    for name, svg in [
        ("milan", programme(db)),
        ("cover", cover(db)),
        ("norway", team_sheet(db, "Norway")),
    ]:
        (folder / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
