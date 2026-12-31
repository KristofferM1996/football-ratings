"""Deploy only the job's source files. No remote Git integration or scheduled refresh."""

import time

from databricks.sdk.service import jobs, workspace

from warehouse import ROOT, SCHEMA, select_warehouse


def deploy(client, paused=False):
    base = f"/Workspace/Users/{client.current_user.me().user_name}/football-ratings/{SCHEMA}"
    files = {
        "compute.py": ROOT / "databricks/compute.py",
        "ratings.py": ROOT / "ratings.py",
    }
    for path in (ROOT / "dbt").rglob("*"):
        rel = path.relative_to(ROOT)
        if (
            path.name != "profiles.yml"
            and not path.is_symlink()
            and (
                rel.as_posix() == "dbt/dbt_project.yml"
                or (
                    rel.parts[1] in {"models", "macros", "tests"}
                    and path.suffix in {".yml", ".sql"}
                )
            )
        ):
            files[rel.as_posix()] = path
    for directory in sorted(
        {str((ROOT / name).parent.relative_to(ROOT).as_posix()) for name in files}
    ):
        if directory != ".":
            client.workspace.mkdirs(f"{base}/{directory}")
    for name, path in files.items():
        client.workspace.upload(
            f"{base}/{name}",
            path.read_bytes(),
            format=workspace.ImportFormat.RAW,
            overwrite=True,
        )
    wh = select_warehouse(client)

    def dbt(*commands):
        return dict(
            commands=list(commands),
            project_directory=base + "/dbt",
            source="WORKSPACE",
            warehouse_id=wh.id,
            catalog="workspace",
            schema=SCHEMA,
        )

    spec = dict(
        name=f"Football Ratings | {SCHEMA}",
        max_concurrent_runs=1,
        environments=[
            dict(environment_key="python", spec=dict(environment_version="4")),
            dict(
                environment_key="dbt",
                spec=dict(
                    environment_version="4",
                    dependencies=["dbt-databricks==1.13.2", "dbt-core==1.12.8"],
                ),
            ),
        ],
        tasks=[
            dict(
                task_key="clean",
                environment_key="dbt",
                dbt_task=dbt(
                    "dbt run-operation load_raw", "dbt build --select tag:clean"
                ),
            ),
            dict(
                task_key="elo",
                environment_key="python",
                depends_on=[dict(task_key="clean")],
                spark_python_task=dict(
                    python_file=base + "/compute.py",
                    source="WORKSPACE",
                    parameters=[SCHEMA, base],
                ),
            ),
            dict(
                task_key="publish",
                environment_key="dbt",
                depends_on=[dict(task_key="elo")],
                dbt_task=dbt("dbt build --select tag:publish"),
            ),
        ],
    )
    if paused:
        spec["schedule"] = dict(
            quartz_cron_expression="0 0 0 1 1 ?",
            timezone_id="UTC",
            pause_status="PAUSED",
        )
    matches = list(client.jobs.list(name=spec["name"]))
    if matches:
        if len(matches) != 1 or matches[0].settings.tags != {
            "project": "football-ratings"
        }:
            raise ValueError("Unmanaged job")
        job_id = matches[0].job_id
        client.jobs.reset(
            job_id,
            jobs.JobSettings.from_dict(
                {**spec, "tags": {"project": "football-ratings"}}
            ),
        )
    else:
        job_id = client.api_client.do(
            "POST",
            "/api/2.2/jobs/create",
            body={**spec, "tags": {"project": "football-ratings"}},
        )["job_id"]
    print(
        "Job deployed. Schedule present:",
        bool(client.jobs.get(job_id).settings.schedule),
    )
    return job_id


def run_job(client):
    job_id = deploy(client)
    run_id = client.jobs.run_now(job_id).run_id
    previous = None
    while True:
        run = client.jobs.get_run(run_id)
        status = [
            (
                t.task_key,
                t.state.life_cycle_state.value,
                t.state.result_state.value if t.state.result_state else "",
            )
            for t in run.tasks
        ]
        if status != previous:
            print(status, flush=True)
            previous = status
        if run.state.result_state:
            if run.state.result_state.value != "SUCCESS":
                raise RuntimeError("Check the run in Jobs & Pipelines")
            return
        time.sleep(15)
