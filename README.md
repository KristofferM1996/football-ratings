# Football Ratings

[![Tests](https://github.com/KristofferM1996/football-ratings/actions/workflows/checks.yml/badge.svg)](https://github.com/KristofferM1996/football-ratings/actions/workflows/checks.yml)

**Which is better at predicting international football: Elo ratings or recent form? I tested both on 6,717 matches, and Elo got 506 more results right.**

The ratings are built from 50,091 matches since 1872, in Python and SQL. I then ran the same analysis in Databricks with dbt, and got the same numbers.

## [See why Elo favoured Italy before Norway won 4–1](https://kristofferm1996.github.io/football-ratings/results.html)

[![Italy 1–4 Norway, World Cup qualifier in Milan. Open the forecasts and inspect each team’s last ten results.](explore/milan.svg)](https://kristofferm1996.github.io/football-ratings/results.html)

Norway had won nine of their last ten games, and recent form gave them a 53% chance in Milan. Elo gave them 15%. Italy led by 131 rating points, and got another 120 for playing at home. On the page you can [remove the home advantage](https://kristofferm1996.github.io/football-ratings/results.html#neutral) and see what changes.

You can also [explore 9,678 upsets](https://kristofferm1996.github.io/football-ratings/), [see how strong your own team has been](https://kristofferm1996.github.io/football-ratings/teams.html), or [follow the match through SQL and dbt](https://kristofferm1996.github.io/football-ratings/dbt/#milan).

`Python` · `SQL` · `SQLite` · `Databricks` · `Delta Lake` · `dbt` · `GitHub Actions`

## What I found out

| Model | Correct | Accuracy | Log loss (lower is better) |
|---|---:|---:|---:|
| **Elo** | **4,069** | **60.58%** | **0.8713** |
| Last ten matches | 3,563 | 53.04% | 1.0086 |
| How often home teams, draws and away teams win | 3,207 | 47.74% | 1.0463 |

- **Elo gave better forecasts in all seven test years,** measured by log loss. I also [drew the months again at random](football/uncertainty.py) 5,000 times, to check that a few lucky months did not decide it.
- **A 90% favourite is not certain.** Elo gave the favourite at least 90% in 248 games. 239 won, eight drew and one lost: [Bahrain, 1–2 against Somalia](https://kristofferm1996.github.io/football-ratings/results.html#match-48976).
- **Elo never picks a draw.** It missed all 1,530 of them. [I tried to fix it](METHOD.md#can-we-improve-the-draw-forecast), gained two correct results, and kept the original.
- **Other settings would not have changed the answer.** The chosen settings were the highest I had tried, so I [tried higher ones](METHOD.md#would-other-settings-change-the-answer) afterwards. Log loss went from 0.8713 to 0.8707, with five fewer correct results. Giving friendlies less weight, or pulling inactive teams back towards the average, did not help on the older matches either.
- **Recent form is sometimes right when Elo is not.** That happened in [399 games](https://kristofferm1996.github.io/football-ratings/results.html#misses), against 905 the other way.

[![Switzerland 1–2 Luxembourg, the least likely win in the archive](explore/cover.svg)](https://kristofferm1996.github.io/football-ratings/)

The least likely win in the whole archive is Switzerland 1–2 Luxembourg in 2008. Elo gave Luxembourg a 0.45% chance. All the upsets are also [in a file](explore/all.csv).

## How it works

```mermaid
flowchart LR
    csv[Match results<br>open data] --> check[Check every row]
    check --> elo[Python<br>ratings, match by match]
    elo --> sql[SQL<br>compare the models]
    sql --> page[Web pages]
    check --> dbx[Databricks and dbt<br>the same analysis]
    dbx -->|same numbers?| sql
```

1. **Check** the source files against known checksums, and set aside rows that contradict each other.
2. **Calculate** the ratings in date order, so a forecast never uses a result from the same day or later.
3. **Compare** the models on the same matches.
4. **Repeat** it in Databricks, with 18 dbt models and 27 tests, and [compare all 100,182 team ratings and 20,151 forecasts](reconcile.py).

![Details of the job run in Databricks. Status: Succeeded. Duration: 2 minutes and 46 seconds.](docs/dbt/databricks.png)

The job run in Databricks on 1 January 2027, with the job numbers covered. These are its three steps, from the [page about dbt](https://kristofferm1996.github.io/football-ratings/dbt/#run):

![Three successful job tasks](docs/dbt/run.png)

[Browse the dbt models](https://kristofferm1996.github.io/football-ratings/dbt/) · [How to run it in Databricks](DATABRICKS.md) · [The method in detail](METHOD.md)

## Try it

To only look around, download the project and open `docs/results.html` or `docs/index.html`. Everything is inside the pages.

To calculate it again, you need Python 3.12 or newer:

```
git clone https://github.com/KristofferM1996/football-ratings.git
cd football-ratings
python ratings.py --download --team Norway
```

Then open `output/pages/index.html`. Leave out `--download` the next time. Your own run only writes to `output/`. Add `--publish` to update the pages in `docs/` too.

## Choices worth explaining

- **Two winners for one game.** The source has opposite scores for Tahiti against New Caledonia on 17 February 1974. The program uses neither, and keeps both in a list of problems. Picking the first row would let the order of the file decide.
- **Two games on one day.** Saint Kitts and Nevis appears twice on 25 May 2025. Both forecasts use the rating from that morning. [A test](tests/test_confidence.py) turns one result around, and checks that no forecast from any of the three models changes before the next day. In dbt, [one test](dbt/tests/no_leakage.sql) checks the ratings and [another](dbt/tests/forecasts_match_ratings.sql) that the Elo forecasts come from them.
- **Settings from old matches, test on new ones.** The settings were chosen on 2010–19, and the models were compared on 2020–26.
- **A new test, locked in advance.** I have already seen the results from 2020–26. The rules for the [next test](METHOD.md#the-next-test) were therefore saved before the matches are played. [GitHub counts the new matches](https://github.com/KristofferM1996/football-ratings/actions/workflows/new-matches.yml) every month.
- **SQLite is enough for 50,000 games.** I used Databricks to learn how to run and check the same work there.

## Tests

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

They need the downloaded data, but no accounts. GitHub Actions also builds every page, figure and table from scratch, and fails if one differs from the file in Git. The page about dbt is the exception, because it needs Databricks. There, a test checks that the SQL shown is the SQL in the project. The website is only published when all of this passes on `main`.

## Limits

- Elo never picks a draw as the most likely result, so it missed all 1,530 of them.
- The model does not adjust for tournament importance, or for teams that have not played for a long time. I [tested both](METHOD.md#would-other-settings-change-the-answer), and left them out.
- Twelve pairs of matches have the same teams, score and city on two days in a row. Some may be one match entered twice. I kept them, and [list them](METHOD.md#account-for-excluded-records).
- The settings were chosen on matches from 2010–19. Estimates for earlier matches, such as the one for Luxembourg, are historical reconstructions.
- The data covers 337 teams from 1872 to November 2026. Scores include extra time, but not shootout goals.

[More about the limits](METHOD.md#limitations)

The code was written with AI coding agents. [MIT licence](LICENSE). The data is [collected by martj42](https://github.com/martj42/international_results/tree/ca84241bb3eed854a1956a2fab442fe4daad40dd) and free to use (CC0).
