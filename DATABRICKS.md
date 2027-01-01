# Reproduce the warehouse run

The [football archive](docs/index.html) and Python CLI work independently. Only use this optional workflow in a personal Databricks Free Edition workspace for learning. Confirm the edition in the UI first. The size check in the script alone cannot determine billing. The four pinned CC0 files and project code are the only inputs.

## First run on Windows

Use Python 3.12+ and the current standalone Databricks CLI on PATH or in `.private/cli`. Run from the repository root. Skip the download if the verified snapshot is already present.

~~~powershell
python ratings.py --download
python -m venv .venv-dbt
$py = '.\.venv-dbt\Scripts\python.exe'
& $py -m pip install -r requirements-dbt.txt
& $py warehouse.py login
& $py warehouse.py inspect
& $py warehouse.py job
& $py warehouse.py compare
~~~

The first login asks for the address of your workspace, or you can add `--host` and the address after `login`. Complete OAuth in the browser. Re-run login if the session expires. The launcher redirects CLI state, local profiles, logs and dbt output into ignored `.private/`. It passes short-lived OAuth authentication to dbt via process environment. Keep logs, profiles, screenshots of account pages and generated dbt targets private. CI needs no workspace access.

## Inspect the results yourself

With the local environment already installed and the job completed, use these commands in PowerShell.

~~~powershell
$py = '.\.venv-dbt\Scripts\python.exe'
& $py warehouse.py dbt build
& $py warehouse.py compare
~~~

The wrapper runs dbt Core against the SQL warehouse. Expect 18 models, 27 passing tests and zero mismatches. In **Catalog → workspace → football_ratings**, open **upsets → Sample Data**, then **strength** and **evaluation**. In **Jobs & Pipelines**, open **Football Ratings | football_ratings** and inspect the three tasks. Try this in SQL Editor.

~~~sql
select rank, date, home, hg, ag, away, round(100 * observed_p, 2) as chance_pct
from workspace.football_ratings.upsets
order by rank limit 10
~~~

## What the job does

1. The PC checks SHA-256 and headers, uploads to a managed Unity Catalog volume and downloads each file to verify its bytes. The [job definition](football_job.py) deploys the dbt project, Python entry point and shared replay to the user's workspace folder. It first checks that the job belongs to this project. Each version of the code gets its own folder, so a deleted model cannot be left behind. Old folders stay until you delete them. Subsequent job runs reuse the volume. The schedule API accepted a paused schedule. Both deployed instances are on demand.
2. **clean** executes [load_raw](dbt/macros/raw.sql), then builds staging and intermediate models. Each pinned record occupies one physical line. The header is checked first. Numbering before parsing preserves the source line even on parallel reads. Delta replacement avoids appending duplicates. Explicit date round trips, digit checks and ordered reasons reproduce SQLite's decisions. [int_issues](dbt/models/intermediate/int_issues.sql) retains the source key and reason. The audit table adds the input values.
3. **elo** runs [Python on serverless compute](databricks/compute.py). Spark reads accepted matches. In-memory SQLite lets the same [select_and_replay](ratings.py) function run all 18 trials and the daily replay. Spark writes history, forecasts and validation as Delta tables. No draw experiment runs here.
4. **publish** builds the twelve [analysis models](dbt/models/marts/) inside the workspace. The archive uses rank minus one to count all strictly earlier fixtures, including tied dates correctly. Explicit casts keep hit rates numeric. Outcome ties prefer home, then draw, then away. Archive ranks break ties by date and record. Only predictions from 2020 onward measure generalisation.

The three Python output tables appear as sources in dbt. The [offline catalogue](docs/dbt/index.html) shows the Python bridge explicitly, as does [this picture](docs/dbt/lineage.png). [Another picture](docs/dbt/run.png) shows the three tasks of the last run. After a successful job and full local dbt build, run `& $py warehouse.py docs` to extract descriptions, source SQL and dependencies, plus task times and outcomes. Review the page before publishing. It excludes raw profiles, queries compiled with workspace metadata, account identities and run links.

## Independent rebuild and negative test

For the first clean-room run, check that `football_rebuild` does not exist yet. This creates a second isolated instance from the same job definition. Later runs replace project tables in place. No schema is dropped.

~~~powershell
$env:FOOTBALL_SCHEMA = 'football_rebuild'
& $py warehouse.py job
& $py warehouse.py compare
Remove-Item Env:FOOTBALL_SCHEMA
& $py warehouse.py dbt test --select probabilities --vars 'fault_copy: true'
& $py warehouse.py dbt build
~~~

The negative test should exit 1 with one failure. A query-only copy adds 0.1 to one home probability. It never changes stored predictions. The ordinary build should then pass.

[Reconciliation](reconcile.py) compares the SQLite output with nine fixed targets, every issue, all 100,182 team appearances by line and team, and all 20,151 forecasts by line and model. The absolute tolerance of 1e-9 Elo points absorbs floating-point differences between Python runtimes while remaining far below a displayed point. The first run agreed within 9.1e-13. Bidirectional EXCEPT ALL between both sets of four raw tables returned no differences.

At this size a single ordered replay fits comfortably in memory. With larger inputs, keep joins and tests distributed, checkpoint team ratings and form at date boundaries, replay from the earliest correction and write versioned outputs before switching readers. Splitting by team would break opponent updates.
