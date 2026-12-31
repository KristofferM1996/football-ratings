# Football Ratings

Can recent form beat Elo in international football? A Python and SQL study of 50,091 matches, reproduced in Databricks with dbt.

**[Open the match report →](https://kristofferm1996.github.io/football-ratings/results.html)** · [Explore 9,678 upsets](https://kristofferm1996.github.io/football-ratings/) · [Databricks job and dbt models](https://kristofferm1996.github.io/football-ratings/dbt/)

[![Italy 1–4 Norway, World Cup qualifier in Milan. Open the forecasts and inspect each team’s last ten results.](explore/milan.svg)](https://kristofferm1996.github.io/football-ratings/results.html)

**Norway had won nine of their last ten games. Why did Elo give them just a 15% chance in Milan?** Italy led by 131 rating points and gained another 120 for playing at home. Recent form gave Norway a 53% chance. [Remove the home advantage](https://kristofferm1996.github.io/football-ratings/results.html#neutral) to see whether it explains the disagreement.

Across 6,717 men’s internationals from 2020 to 2026, **Elo got 506 more results right**. [Inspect the 399 games where recent form alone was right](https://kristofferm1996.github.io/football-ratings/results.html#misses), or explore the 905 where only Elo was right.

<details>
<summary>Preview the interactive comparison</summary>

[![Explore predictions by team and year](explore/comparison.png)](https://kristofferm1996.github.io/football-ratings/results.html#misses)

</details>

## How reliable was that lead?

Elo had lower log loss in each of the seven test years. The mean reduction against recent form was **0.1373**. [Resampling whole months](football/uncertainty.py) 5,000 times gave a 95% interval of 0.1218 to 0.1511. Pairing forecasts on the same fixtures keeps a difficult month difficult for both models.

| Model | Correct | Accuracy | Log loss ↓ |
| --- | ---: | ---: | ---: |
| **Elo** | **4,069** | **60.58%** | **0.8713** |
| Last ten matches | 3,563 | 53.04% | 1.0086 |
| Historical frequencies by venue | 3,207 | 47.74% | 1.0463 |

Elo missed **all 1,530 draws** as first choices. Its draw weight was too small to outrank both win probabilities. [An experimental adjustment](draws.svg) improved the total by just two correct calls. I kept Elo as the benchmark because the experiment followed inspection of the test period.

## How safe is a 90% favourite?

Elo gave the favourite at least a 90% chance of winning in 248 games. **239 won, eight drew, one lost.** [Bahrain lost 1–2 to Somalia](https://kristofferm1996.github.io/football-ratings/results.html#match-48976). In this group the average forecast was 93.2% and the actual win rate was 96.4%. Below 80%, favourites won less often than predicted in all five bands.

[Inspect the nine misses](https://kristofferm1996.github.io/football-ratings/results.html#confidence) · [Check all 248 forecasts](explore/favourites.csv) · [Read the SQL](sql/confidence.sql)

<details>
<summary>See the 248 matches and the calibration table</summary>

[![Observed win rates and all nine favourites that failed to win](explore/confidence.png)](https://kristofferm1996.github.io/football-ratings/results.html#confidence)

</details>

## Databricks and dbt

**[Explore the dbt catalogue](https://kristofferm1996.github.io/football-ratings/dbt/)** · [Job run](docs/dbt/run.png) · [Lineage](docs/dbt/lineage.png) · [Reproduce the run](DATABRICKS.md)

[Follow Italy–Norway from CSV line 48968 to the three predictions](https://kristofferm1996.github.io/football-ratings/dbt/#milan) · [Run the same SQL](sql/milan.sql)

A [three-stage Databricks job](football_job.py) reads four checksum-verified files from Unity Catalog into Delta, runs dbt checks, replays [the same Python model](ratings.py) used locally and builds the analysis tables. The complete dbt build covers **18 models and 26 tests**.

Two decisions changed which data the model could use.

- **Two winners for one game.** Source lines 9650 and 9651 give opposite scores for Tahiti against New Caledonia on 17 February 1974. [The staging model](dbt/models/staging/stg_results.sql) flags both. The audit table preserves both accounts. Choosing the first row would let file order settle the result.
- **Two games on one date.** Saint Kitts and Nevis appears twice on 25 May 2025. Both forecasts use the same opening rating. [See the arithmetic](https://kristofferm1996.github.io/football-ratings/results.html#audit) and the [test for information leakage](dbt/tests/no_leakage.sql).

A rebuild in an empty schema matched [all nine benchmarks](reconcile.py). The largest absolute difference over 100,182 team appearances was 9.1 × 10⁻¹³ Elo points. I also changed one probability in a [query-only copy](dbt/tests/probabilities.sql). The test reported exactly one failing row.

SQLite is enough for 50,000 games. I used Databricks Free Edition to learn how to orchestrate and verify the workflow. With larger data, I would checkpoint the daily state and replay only from the earliest changed date. The public archive remains self-contained.

<details>
<summary>View the successful run and follow the data</summary>

These offline report screenshots use task results from the Databricks Jobs API and dependencies from the dbt manifest.

![Three successful job tasks](docs/dbt/run.png)
![From source records through Python to upsets and evaluation](docs/dbt/lineage.png)

</details>

## The historical archive

[![Switzerland 1–2 Luxembourg, the least likely win in the archive](explore/cover.svg)](https://kristofferm1996.github.io/football-ratings/)

[Switzerland 1–2 Luxembourg](https://kristofferm1996.github.io/football-ratings/) is the least likely win in 50,091 fixtures. Luxembourg’s estimated chance was **0.45%**. This is a historical reconstruction. The model settings came from 2010–19, after the 2008 match.

**[Launch interactive demo →](https://kristofferm1996.github.io/football-ratings/)** · [World Cup 2026](https://kristofferm1996.github.io/football-ratings/#world-cup-2026) · [Norway](https://kristofferm1996.github.io/football-ratings/#norway) · [Download the upsets](explore/all.csv) · [Ranking SQL](sql/archive.sql) · [Method](METHOD.md)

## Run the archive offline

After downloading and extracting the project, open **`docs/results.html`** for the comparison or **`docs/index.html`** for the archive in your browser. All matches are embedded. No Python installation, account or server is needed to explore them. Choose **World Cup 2026** to see the 13 underdog wins, or **Model results** to compare the three models.

## Rebuild from source

With Python 3.12+ and SQLite math functions, run this once from the project directory.

~~~powershell
python ratings.py --download --team Norway
~~~

Open `Upsets.html` in a browser. Pick **Surprise me** to draw a match from the current list, or use **Search** to find a team, opponent, competition or year. For later offline runs, omit `--download`. The pipeline uses the Python standard library. [Continuous integration](.github/workflows/checks.yml) defines a clean rebuild and test run. [Test commands](METHOD.md#tests) use pytest and Ruff.

## Limits

- Elo never picks a draw as the most likely result, so it missed all 1,530 of them.
- The model does not adjust for tournament importance, or for teams that have not played for a long time.
- The settings were chosen on matches from 2010–19. Estimates for earlier matches are historical reconstructions.
- The data covers 337 teams from 1872 to November 2026. Scores include extra time, but not shootout goals.

[More about the method and its limits](METHOD.md#limitations)

[Data by martj42, CC0](https://github.com/martj42/international_results/tree/ca84241bb3eed854a1956a2fab442fe4daad40dd) · Code created with AI agents.
