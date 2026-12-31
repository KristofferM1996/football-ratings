# Football Ratings

**[Launch interactive demo →](https://kristofferm1996.github.io/football-ratings/)** · [World Cup 2026](https://kristofferm1996.github.io/football-ratings/#world-cup-2026) · [Norway](https://kristofferm1996.github.io/football-ratings/#norway) · [All matches](https://kristofferm1996.github.io/football-ratings/#matches)

A Python and SQL analysis of 50,091 men’s international matches. How often does the underdog win, and can Elo predict results better than recent form?

**[Browse 9,678 upsets](explore/all.csv)** · [World Cup](explore/world-cup.csv) · [2026 World Cup](explore/world-cup-2026.csv) · [EURO](explore/euro.csv) · [Norway](explore/norway.csv) · [Model results](report.svg)

[![Open the upset rankings. Switzerland 1–2 Luxembourg was the least likely win in the archive.](explore/cover.svg)](https://kristofferm1996.github.io/football-ratings/)

**Zürich, 10 September 2008.** Switzerland hosted Luxembourg in a World Cup qualifier. Elo gave the Swiss a 94.99% chance to win. Luxembourg took all three points. Across 50,091 men's internationals, no winner started with a lower estimated chance.

Open a ranking above and use the search field above the CSV table to find a team or year. The winning team’s score appears first. The percentages estimate the chance of winning, regardless of the exact score. [See Norway’s 884-match history](explore/norway.svg).

<details>
<summary><strong>Preview the demo · 2026 World Cup</strong></summary>

![The World Cup filter shows 13 underdog wins, led by South Africa beating South Korea 1–0](explore/preview.png)

South Africa beat South Korea 1–0 with an estimated win probability of 12.28%. [Browse all 13 upsets](explore/world-cup-2026.csv). [Open this view in the interactive archive](https://kristofferm1996.github.io/football-ratings/#world-cup-2026).

</details>

## Does Elo beat recent form?

On the same 6,717 matches from 2020 to 2026, Elo got **506 more outcomes right** than a model based on each team’s last ten matches. It also had lower log loss in all seven years.

| Model | Correct | Accuracy | Log loss ↓ |
| --- | ---: | ---: | ---: |
| **Elo** | **4,069** | **60.58%** | **0.8713** |
| Last ten matches | 3,563 | 53.04% | 1.0086 |
| Historical frequencies by venue | 3,207 | 47.74% | 1.0463 |

The biggest weakness was draws. Elo assigned them a probability but never ranked them first. [An experimental adjustment](draws.svg) improved the total by just two correct calls. I kept Elo as the benchmark because the experiment followed inspection of the test period.

## Inside the project

| Question | Implementation |
| --- | --- |
| What happened to two conflicting Tahiti results? | [SQL checks and audit trail](sql/checks.sql) |
| How can two games on the same day avoid leaking results? | [Daily Elo replay in Python](ratings.py) |
| How are all-time upsets ranked? | [Pre-match ratings and SQL window functions](sql/archive.sql) |
| How stable was the gain over recent form? | [Paired monthly resampling](football/uncertainty.py) |
| How can I verify it? | [Tests](tests/) · [Method and reproducibility](METHOD.md) |

## Run the archive offline

After downloading and extracting the project, open **`docs/index.html`** in your browser. All matches are embedded. No Python installation, account or server is needed to explore them. Choose **World Cup 2026** to see the 13 underdog wins, or **Model results** to compare the three models.

## Rebuild from source

With Python 3.12+ and SQLite math functions, run this once from the project directory.

~~~powershell
python ratings.py --download --team Norway
~~~

Open `Upsets.html` in a browser. Pick **Surprise me** to draw a match from the current list, or use **Search** to find a team, opponent, competition or year. For later offline runs, omit `--download`. The pipeline uses the Python standard library. [Continuous integration](.github/workflows/checks.yml) defines a clean rebuild and test run. [Test commands](METHOD.md#tests) use pytest and Ruff.

**Scope** · 337 teams from 1872 to November 2026. Settings were selected on 2010–19. Earlier estimates are historical reconstructions. The original test covers 2020 onward. Scores include extra time and exclude shootout goals.

[Data by martj42, CC0](https://github.com/martj42/international_results/tree/ca84241bb3eed854a1956a2fab442fe4daad40dd) · Code created with AI agents.
