"""One match programme, built from the same fixture and model outputs as the archive."""

from html import escape

LINE = 48968


def shirt(italy):
    colour, light, dark = (
        ("#2258ce", "#4982f1", "#102e85")
        if italy
        else ("#db342a", "#ff6051", "#9b1723")
    )
    flag = (
        '<path fill="#008965" d="M35 57h10v21H35z"/><path fill="#f5f3df" d="M45 57h10v21H45z"/><path fill="#da2927" d="M55 57h10v21H55z"/>'
        if italy
        else '<path fill="#e42c29" d="M35 57h30v21H35z"/><path stroke="#fff" stroke-width="6" d="M45 57v21M35 67h30"/><path stroke="#152557" stroke-width="3" d="M45 57v21M35 67h30"/>'
    )
    number = (
        "M-19 111L2 95H16V190H-3V118L-19 130Z"
        if italy
        else "M-9 95H12L-13 151H6V125H25V151H34V167H25V190H6V167H-34V151Z"
    )
    return f"""<path d="M-31 0L-99 22L-155 87L-106 123L-77 91L-83 227Q0 236 83 227L77 91L106 123L155 87L99 22L31 0Z"
        fill="{colour}" stroke="#101d44" stroke-width="5"/>
    <path d="M-32 2L-98 24L-150 86L-89 39L-42 26L0 42L41 19L98 24L30 2Z" fill="{light}"/>
    <path d="M-100 26L-79 92L-103 119L-89 75ZM97 26L79 91L105 119L97 82L130 100Z
        M-77 98L-42 151L-71 135L-64 220L58 201L49 143L65 169L77 91L81 225Q0 233 -81 225Z" fill="{dark}"/>
    <path d="M-79 88L-84 41L-32 22L-67 50L-59 110ZM-50 166L-11 211L-45 195Z" fill="{light}"/>
    <path d="M-148 80L-101 114M148 80L101 114" stroke="#fff4d9" stroke-width="9"/>
    <path d="M-32 2Q0 64 32 2Z" fill="#101d44" stroke="#fff4d9" stroke-width="7"/>
    <path d="M-81 223Q0 231 81 223" stroke="#fff4d9" opacity=".55" stroke-width="2" fill="none"/>
    <path d="M-67 58L-36 49L-48 64L-64 68Z" fill="#fff4d9"/>
    <path d="M33 55h34v25H33Z" fill="#fff4d9"/>{flag}
    <path fill="#fff4d9" d="{number}"/>
    <path d="M-77 95L-41 211L-76 225ZM77 95L53 217L79 225Z" fill="url(#halftone)"/>"""


def programme(db):
    home, hg, ag, away, city, day = db.execute(
        "select home,hg,ag,away,city,date from matches where line=?", (LINE,)
    ).fetchone()
    if (home, hg, ag, away, city, day) != (
        "Italy",
        1,
        4,
        "Norway",
        "Milan",
        "2025-11-16",
    ):
        raise ValueError("Match illustration no longer matches its source")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 1200 385" aria-labelledby="fixture-title">
    <title id="fixture-title">{home} {hg}–{ag} {away}, World Cup qualifier in Milan, 16 November 2025</title>
    <defs><pattern id="halftone" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.7" fill="#0a1336" opacity=".48"/></pattern>
    <pattern id="speed" width="15" height="15" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="6" height="15" fill="#121e47" opacity=".55"/></pattern></defs>
    <rect width="1200" height="385" fill="#111e47"/>
    <path fill="#2043ad" d="M0 0H395L123 385H0Z"/><path fill="#bd251e" d="M1200 0H1078L806 385H1200Z"/>
    <path fill="url(#speed)" d="M0 0H318L46 385H0ZM1200 0H1155L883 385H1200Z"/>
    <g fill="none" stroke="#fff4d9" opacity=".21" stroke-width="2">
    <rect x="22" y="20" width="1156" height="345"/><path d="M600 20V365M22 91H144V294H22M1178 91H1056V294H1178"/>
    <circle cx="600" cy="192" r="133"/></g>
    <g transform="translate(212 52) rotate(-10 0 115)">{shirt(True)}</g>
    <g transform="translate(988 52) rotate(10 0 115)">{shirt(False)}</g>
    <g fill="#fff4d9" text-anchor="middle" font-family="Arial,sans-serif" font-weight="bold">
    <text x="600" y="54" font-size="20" letter-spacing="3">WORLD CUP QUALIFIER</text>
    <g fill="#ffdb56" transform="translate(600 99)">
    <path d="M-175 40L-124 0H-85V175H-132V57L-175 89ZM-42 76H42V103H-42ZM115 0H160L106 100H142V56H182V100H199V132H182V175H142V132H63V100Z"/></g>
    <g font-size="39" letter-spacing="4"><text x="212" y="342">ITALY</text><text x="988" y="342">NORWAY</text></g>
    <text x="600" y="338" font-size="21" font-family="Courier New,monospace">MILAN · 16 NOV 2025</text></g></svg>"""


def feature(db):
    from football.comparison import word
    from ratings import PRIOR_GAMES, probabilities

    home, away, bonus, home_p, draw_p, away_p = db.execute(
        "select home_elo,away_elo,home_bonus,p_home,p_draw,p_away from archive where line=?",
        (LINE,),
    ).fetchone()
    draw = db.execute(
        "select draw from validation order by loss,k,bonus,draw limit 1"
    ).fetchone()[0]
    recent = db.execute(
        "select p_home,p_draw,p_away from forecasts where line=? and model='Last ten'",
        (LINE,),
    ).fetchone()
    neutral = probabilities(home - away, draw)
    prior = db.execute(
        "select p_away from forecasts where line=? and model='Venue'", (LINE,)
    ).fetchone()[0]

    def record(team, won):
        rows = db.execute(
            """select goals_for>goals_against,goals_for<goals_against from team_history
            where team=? and date<(select date from matches where line=?)
            order by date desc,line desc limit 10""",
            (team, LINE),
        ).fetchall()
        return sum(row[0 if won else 1] for row in rows)

    wins, defeats = record("Norway", True), record("Italy", False)
    total = wins + defeats
    earlier = db.execute(
        """select goals_for,goals_against from team_history
        where team='Norway' and opponent='Italy' and date<(select date from matches where line=?)
        order by date desc limit 1""",
        (LINE,),
    ).fetchone()

    def strip(label, ps):
        parts = "".join(f'<span style="width:{p:.6%}">{p:.1%}</span>' for p in ps)
        return f'<div class="strip"><strong>{label}</strong><div>{parts}</div></div>'

    def form(team):
        games = db.execute(
            """select date,opponent,goals_for,goals_against from team_history
            where team=? and date<(select date from matches where line=?)
            order by date desc,line desc limit 10""",
            (team, LINE),
        ).fetchall()
        marks = []
        lines = []
        for day, opponent, gf, ga in reversed(games):
            result = "W" if gf > ga else "L" if gf < ga else "D"
            name = escape(opponent)
            marks.append(
                f'<span class="{result}" title="{day} · {name} · {gf}–{ga}">{result}</span>'
            )
            lines.append(
                f"<li><time>{day}</time> <span>{name}</span> <b>{gf}–{ga}</b></li>"
            )
        return f'<div><b>{team}</b><div class="marks">{"".join(marks)}</div><ol>{"".join(lines)}</ol></div>'

    return f"""<section class="milan" id="milan">
    <div class="feature-art">{programme(db)}</div>
    <div class="story">
    <div><small>Milan &nbsp; / &nbsp; 16 Nov 2025</small>
    <h1>Why was Italy the favourite?</h1>
    <p>Norway had won {word(wins)} of their last ten games, including a {earlier[0]}–{earlier[1]} win over Italy. Recent form put Norway ahead. Elo still favoured Italy by {home - away:.0f} rating points before adding {bonus} for playing at home.</p>
    </div>
    <div class="forecast">
    <div class="keyline"><b>Italy</b><b>Draw</b><b>Norway</b></div>
    {strip("Elo", (home_p, draw_p, away_p))}
    {strip("Last ten", recent)}
    <details id="neutral"><summary>Would a neutral venue flip Elo’s pick?</summary>
    {strip("Neutral", neutral)}
    <p>No. Removing the home bonus raises Norway’s chance from {away_p:.2%} to {neutral[2]:.2%}. Italy stays ahead. This changes only the venue assumption for this match.</p></details>
    </div></div>
    <a class="trace" href="dbt/index.html#milan">Trace this match through SQL and dbt →</a>
    <details class="prior"><summary>See each team’s last ten games</summary>
    <p>Oldest first, with the listed team’s goals first. The June meeting counts once for each side.</p>
    <div class="history">{form("Italy")}{form("Norway")}</div>
    <p>{word(wins).capitalize()} Norway wins and {word(defeats)} Italy losses give {total} results in Norway’s favour. The model adds {word(PRIOR_GAMES)} games of prior weight using the historical away win rate on non-neutral grounds. Norway’s forecast is ({total} + {PRIOR_GAMES} &times; {prior:.2%}) ÷ {20 + PRIOR_GAMES} = {recent[2]:.2%}.</p>
    <a href="#match-{LINE}">Inspect both forecasts and the source line ↓</a></details>
    </section>"""
