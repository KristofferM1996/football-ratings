# Method and reproducibility

[Back to Football Ratings](README.md)

**Open `docs/index.html` locally** to browse all 50,091 matches from 1872 to 2026. The checked-in demo works offline. A fresh build writes the same pages to `output/pages/`. No server is required. Choose **World Cup**, **EURO**, **Norway upsets**, **Shock draws** or **Biggest wins**. To explore a rivalry, choose **All matches** and enter two teams in either order. Open a row for the venue, ratings, prior appearances and all three probabilities. Your search is kept in the address, so you can share it. `docs/teams.html` shows one or two teams through time.

| Rank | All-time underdog wins | Date | Estimated win probability |
| ---: | --- | --- | ---: |
| 1 | Switzerland 1–2 Luxembourg | 2008-09-10 | 0.45% |
| 2 | South Korea 2–3 Luxembourg | 1980-05-09 | 0.71% |
| 3 | Greece 0–1 Faroe Islands | 2014-11-14 | 0.88% |

[archive.sql](sql/archive.sql) ranks the 9,678 wins by the less likely side using full-precision pre-match outcome probabilities. Ties use date and source row. The optional experience filter requires ten prior matches per side before the day began. The pre-2020 reconstruction uses settings selected on 2010–19 and is separate from the evaluation. See `output/upsets.csv` for the complete ranking and `output/surprises.csv` for all outcomes in the original test period.

**Can Elo beat recent form in men's international football?** Across 6,717 matches, Elo got 506 more outcomes right than the last-ten model. It also gave the actual result a better probability on average by log loss in each of seven test years. Its biggest weakness was draws.

![Annual log loss, Norway's rating history, draw forecasts and the three least likely results at the 2026 World Cup](report.svg)

[Explore the draw experiment](draws.svg) · [Review the SQL](sql/draws.sql) · [Inspect the tests](tests/test_draws.py)

## Check the forecast probabilities

[The comparison](docs/results.html) asks two questions. Did the most likely result happen? Across games with similar probabilities, how often did that result happen? A 90% forecast can lose a game. A large enough set of 90% forecasts should win about nine in ten.

[SQLite](sql/confidence.sql) groups each match by its largest Elo probability, using the unrounded value before looking at the result. A forecast of exactly 0.90 goes into the highest band. For these settings a draw can never be the highest probability. Each row contributes once. This differs from the [dbt calibration model](dbt/models/marts/calibration.sql), which checks home, draw and away separately.

For the [top band](explore/favourites.csv), compare the sum of predicted probabilities with the outcome counts. The forecasts imply 231.1 wins, 14.7 draws and 2.1 losses. The actual counts were 239, 8 and 1. This is an exploratory check on the same holdout. Team schedules overlap, the grouping was examined after evaluation and the sample contains few losses. I would test any proposed adjustment on later fixtures before adopting it.

~~~sql
SELECT lower_pct, games, wins, draws, defeats,
       round(predicted * 100, 1) AS forecast_pct,
       round(observed * 100, 1) AS won_pct
FROM confidence_bands ORDER BY lower_pct
~~~

## Try it

Python 3.12+ with SQLite math functions. The pipeline uses only the standard library. From the project directory in PowerShell, run the following on a fresh checkout.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python ratings.py --download --team Norway
~~~

After the first download, work offline. Replace Norway with any team in `output/ratings.csv`. Quote names containing spaces.

~~~powershell
.\.venv\Scripts\python ratings.py --team Norway
~~~

Open [the one-page report](report.svg) and look up **16 November 2025** in `output/team.csv`. Italy hosted Norway. The pre-match probabilities were 63.42% for Italy, 21.58% for a draw and **14.99% for Norway**. Norway won 4–1 and gained 35.62 points, moving from 1,941.47 to 1,977.09. A 1–0 away win would have produced the same update. The model predicts outcomes, not exact scores.

The main report always features Norway. Open `output/team.svg` for your selected team's full history, peak rating, record and three most surprising test results. The optional team argument replaces the team export and prints that team's five least likely test outcomes. Runs without the argument leave any previous team export in place.

A normal run only writes to `output/`. `--publish` also updates the files in Git: the pages in `docs/`, the tables and figures in `explore/`, `report.svg` and `draws.svg`. GitHub Actions runs it and fails if Git sees a difference.

The ready-made tables open directly on GitHub: [all upsets](explore/all.csv), [World Cup](explore/world-cup.csv), [World Cup 2026](explore/world-cup-2026.csv), [EURO](explore/euro.csv) and [Norway](explore/norway.csv), with [Norway’s history as a figure](explore/norway.svg).

## Choices worth explaining

### Simulate the information available before kickoff

[The source snapshot](https://github.com/martj42/international_results/tree/ca84241bb3eed854a1956a2fab442fe4daad40dd) by martj42 is CC0. Four CSV files are pinned by revision and SHA-256. The first match was played on 30 November 1872 and the last on 17 November 2026.

| Period | Purpose |
| --- | --- |
| 1872–2009 | Build ratings, recent form and outcome frequencies |
| 2010–2019 | Choose among 18 settings by mean log loss on 9,795 matches |
| 2020–2026 | Freeze settings and replay 6,717 matches in date order |

Kickoff times are missing. For 90 team-days a team played more than once. All models predict the whole day from the opening state. Each match contributes a separate rating change. Changes are summed at day end. Ties in the recent-form window follow source order after the day closes.

### Compare probabilities on the same games

| Model | Correct | Accuracy | Log loss ↓ | Brier ↓ |
| --- | ---: | ---: | ---: | ---: |
| Elo | 4,069 | 60.58% | 0.8713 | 0.5123 |
| Last ten | 3,563 | 53.04% | 1.0086 | 0.5989 |
| Venue | 3,207 | 47.74% | 1.0463 | 0.6304 |

**Venue** tracks historical home wins, draws and away wins separately on neutral and non-neutral grounds. Each outcome starts with one count. **Last ten** pools each team's last ten outcomes from the home team's perspective, adding five pseudo-results distributed according to Venue to smooth small samples.

**Elo** starts each team at 1,500. Add 120 to the home team's rating on non-neutral grounds. For the resulting home-minus-away gap, set `s = 10^(gap/400)`. Normalize the Davidson weights `(s, 0.7 × √s, 1)` to get the three probabilities. The home change is `48 × (actual − expected)`, where a win earns one point, a draw half and a loss zero. The away change has the opposite sign.

Log loss averages the negative natural log of the probability assigned to the outcome. The multiclass Brier score averages the sum of squared errors across all three probabilities. Accuracy picks the highest probability, breaking ties in home, draw, away order.

**Where did the 506 extra hits come from?** Both Elo and Last ten got 3,164 right. Elo alone got 905 right and Last ten alone got 399 right. Both missed 2,249. At the 2026 World Cup, Elo got 67 of 104 right, compared with 59 for Last ten and 49 for Venue.

### Trace a result to its source

| Stage | Code | What to inspect |
| --- | --- | --- |
| Ingest | [data.py](football/data.py) | Checksums, headers, field counts and row counts |
| Validate | [checks.sql](sql/checks.sql) | `audit.csv` for flagged rows and `completeness.csv` for missing details |
| Replay | [ratings.py](ratings.py) | `validation.csv`, `history.csv` and `forecasts.csv` |
| Evaluate | [analysis.sql](sql/analysis.sql) | `breakdown.csv`, `paired.csv`, `calibration.csv` and `surprises.csv` |
| Present | [report.py](football/report.py) | A self-contained SVG regenerated from the database |

Exports live in `output/`. Join match exports to `matches.csv` by `line`, the source record number counting the header as 1. Forecast codes 0, 1 and 2 mean home win, draw and away win. Calibration groups probabilities in ten-percentage-point bins. Positive bias means overprediction. Team probabilities are blank before the test window.

The full database is rebuilt locally as `output/football.sqlite`. Try this query to trace the World Cup results in the report.

~~~sql
SELECT date, home, hg, ag, away, round(100 * observed_p, 2) AS outcome_pct
FROM surprises
WHERE tournament = 'FIFA World Cup' AND date LIKE '2026-%'
ORDER BY observed_p, line
LIMIT 3;
~~~

### Account for excluded records

Of 50,093 source results, 50,091 passed. Records 9650 and 9651 disagree on Tahiti vs New Caledonia on 17 February 1974. Both remain in the audit trail. The shootout file contains one unmatched fixture and 37 non-draw scores, possibly due to aggregate ties. Auxiliary records never affect forecasts.

Twelve pairs of accepted matches have the same teams, score and city on two consecutive days, such as Argentina 4–0 Bolivia on 30 September and 1 October 2026. They could be one match entered twice, or two real matches. The source does not say, so they stay in the ratings. `output/possible_repeats.csv` lists them.

Scores include extra time and exclude shootout goals.

## Would other settings change the answer?

All three chosen settings were the highest in the grid, so better ones could lie outside it. [robustness.py](football/robustness.py) tries 180 combinations, up to K 80, home bonus 180 and draw weight 1.0. It always chooses on one decade and measures on the years after.

| Chosen on | Measured on | Published settings, log loss | Best from the wider grid | Its log loss | Correct, published / wider |
| --- | --- | ---: | --- | ---: | ---: |
| 1980–89 | 1990–99 | 0.9205 | K 64, home 160, draw 0.9 | 0.9160 | 3,985 / 3,987 |
| 1990–99 | 2000–09 | 0.9055 | K 64, home 160, draw 0.8 | 0.9028 | 5,539 / 5,537 |
| 2000–09 | 2010–19 | 0.9025 | K 56, home 140, draw 0.8 | 0.9010 | 5,710 / 5,703 |
| 2010–19 | 2020–26 | 0.8713 | K 56, home 140, draw 0.8 | 0.8707 | 4,069 / 4,064 |

The wider grid gives slightly better probabilities in every period, and about the same number of correct results. The last row is small next to the lead of 0.1373 over Last ten. I kept the published settings, because I had already seen the results from 2020–26. The published settings were themselves chosen on 2010–19, so only the last row is a fair test of them.

Two other rules were tried with the published settings, and chosen on 2010–19:

| Rule | Log loss 2010–19 | Log loss 2020–26 | Correct 2020–26 |
| --- | ---: | ---: | ---: |
| **No change** | **0.9025** | 0.8713 | 4,069 |
| Friendlies count 75% | 0.9029 | 0.8714 | 4,073 |
| Friendlies count 50% | 0.9047 | 0.8726 | 4,076 |
| Inactive teams move 5% a year towards 1,500 | 0.9040 | 0.8738 | 4,060 |
| Inactive teams move 10% a year towards 1,500 | 0.9055 | 0.8760 | 4,054 |

Neither rule improved the years used to choose, so neither was adopted. Inactivity counts from one year after the last match. All results are in [robustness.csv](explore/robustness.csv).

~~~powershell
.\.venv\Scripts\python -m football.robustness
~~~

## The next test

The results from 2020–26 are known, so they can no longer be used to choose between models. These rules were saved on 2 January 2027, before the matches they are measured on:

- Matches from 3 January 2027 count. Matches between the pinned data and that date only update the ratings.
- Three models are compared, and none of them is adjusted along the way: Elo with the published settings, Elo with the best settings from the wider grid (K 56, home 140, draw 0.8), and Last ten.
- Lowest log loss is best. There is no conclusion before 1,000 matches.

[new_matches.py](football/new_matches.py) fetches the newest source file and measures them. GitHub Actions runs it on the first day of every month and shows the answer in [the run](https://github.com/KristofferM1996/football-ratings/actions/workflows/new-matches.yml). It does not change the published ratings.

~~~powershell
.\.venv\Scripts\python -m football.new_matches
~~~

## Can we improve the draw forecast?

![Comparison of the original model and adaptive draw probabilities, with a Finland–Wales example](draws.svg)

**Decision — retain the original Elo as the benchmark.** The adjustment gained two correct outcomes in 6,717 matches. It improved log loss in six of seven years but lost ground in 2020. This experiment started after inspecting the original test results, so it needs a fresh evaluation on future games.

| Replay, 2020–26 | Mean draw probability | Draw Brier ↓ | Three-way log loss ↓ | Correct |
| --- | ---: | ---: | ---: | ---: |
| Original Elo | 20.62% | 0.17172 | 0.87127 | 4,069 |
| Adaptive draw | 21.54% | 0.17082 | 0.86913 | 4,071 |

The observed draw rate was 22.78%. Draw Brier measures squared error on the binary draw event. It differs from the three-outcome score above.

### Reconstruct one forecast

1. In [draws.sql](sql/draws.sql), compute each team's mean total match goals over the previous 730 days. Add five hypothetical games with 13 goals in total to stabilize sparse records. Take the average of the two team means.
2. Group previous fixtures by friendly status, absolute venue-adjusted Elo gap (100-point bands capped at 600+) and scoring level (cutoffs 2.25, 2.75 and 3.25). SQL windows exclude the entire current date. Earlier matches in the replay become available on subsequent dates.
3. Blend the previous draw count with the original probability. Compare prior weights 10, 50, 200 and 1,000 by binary log loss in 2010–19. The best was 50. Preserve the original ratio of home and away wins when dividing the remaining probability.
4. For Finland vs Wales the calculation was `(180 + 50 × 0.25909) / (512 + 50) = 0.34334`. The draw narrowly overtook Wales at 34.21%. The game ended 0–0.

### How stable is the difference?

[uncertainty.py](football/uncertainty.py) resamples the 74 calendar months containing matches 5,000 times with replacement using seed 1872. Each sample keeps the same fixtures for each model, weighting by match count. The middle 95% of mean log-loss reductions spans **0.12183 to 0.15112** for Elo over Last ten and **0.00018 to 0.00409** for Adaptive over Elo. This accounts for clustering within a month. It does not capture dependence across months, model selection, or the effect of seeing this period before designing the experiment.

Inspect `output/draw_trials.csv`, `draw_replay.csv`, `draw_summary.csv` and `uncertainty.csv` for the selection, individual probabilities, annual scores and intervals. The original forecasts, team profiles and surprise rankings still use the benchmark.

## Tests

Install development dependencies after creating the environment. The tests need the pinned files in `raw/` and run offline. The browser check opens a temporary copy of the report in headless Chrome or Chromium with an isolated profile. It skips when neither browser is available, except on GitHub, where that is an error. It checks the three pages on a wide and a narrow screen: filters, sorting, paging, shared addresses, annual results against SQL and match links.

~~~powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
~~~

The suite checks malformed rows, reference integrity, conservation of rating points, time boundaries, identical evaluation samples, paired counts, calibration bins, an away-team example and agreement between the SVG and the replay.

## Limitations

- **Draws** accounted for 22.78% of matches against a mean forecast of 20.62%. The draw weight is 0.7 times the geometric mean of the win weights, so a draw can never outrank both wins. All 1,530 draws were missed by the top choice.
- The selected settings sit on the grid boundary. A [wider search](#would-other-settings-change-the-answer) gave almost the same result. The test period has already been examined. Any new tuning should use older validation windows and a fresh future evaluation.
- This retrospective analysis uses one snapshot with current team identities. Later corrections may be present. Inactive teams keep their last rating. There is no adjustment for inactivity or tournament importance, which were tested, or for margin of victory, which was not.

The code was written with AI coding agents.
