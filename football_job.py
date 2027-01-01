"""Deploy only the job's source files. No remote Git integration or scheduled refresh."""

import hashlib
import time

from databricks.sdk.service import jobs, workspace

from warehouse import ROOT, SCHEMA, LocalError, select_warehouse

PYTHON = {"compute.py": "databricks/compute.py", "ratings.py": "ratings.py"}

TAGS = {"project": "football-ratings"}
ENDED = {"TERMINATED", "SKIPPED", "INTERNAL_ERROR"}


def source_files():
    files = {name: ROOT / path for name, path in PYTHON.items()}
    for folder in ("models", "macros", "tests"):
        for path in (ROOT / "dbt" / folder).rglob("*"):
            if path.suffix in {".yml", ".sql"} and not path.is_symlink():
                files[path.relative_to(ROOT).as_posix()] = path
    files["dbt/dbt_project.yml"] = ROOT / "dbt/dbt_project.yml"
    # The same text on Windows and Linux, so the version is the same too.
    return {
        name: path.read_bytes().replace(b"\r\n", b"\n")
        for name, path in sorted(files.items())
    }


def version(files):
    digest = hashlib.sha256()
    for name, content in files.items():
        digest.update(f"{name}\0{len(content)}\0".encode() + content)
    return digest.hexdigest()[:12]


def own_job(client):
    """Find the job, and stop before any upload if the name belongs to another one."""
    matches = list(client.jobs.list(name=f"Football Ratings | {SCHEMA}"))
    if not matches:
        return None
    if len(matches) != 1 or matches[0].settings.tags != TAGS:
        raise LocalError(
            "A job with this name exists, but this project did not make it"
        )
    return matches[0].job_id


def upload_source(client, base, files):
    for directory in sorted({f"{base}/{name}".rpartition("/")[0] for name in files}):
        client.workspace.mkdirs(directory)
    for name, content in files.items():
        client.workspace.upload(
            f"{base}/{name}",
            content,
            format=workspace.ImportFormat.RAW,
            overwrite=True,
        )
    # dbt would also run a model that should not be there.
    extra = {
        item.path.removeprefix(base + "/")
        for folder in ("models", "macros", "tests")
        for item in client.workspace.list(f"{base}/dbt/{folder}", recursive=True)
        if item.object_type != workspace.ObjectType.DIRECTORY
    } - set(files)
    if extra:
        raise LocalError(f"Unexpected files in the job folder: {sorted(extra)}")


def deploy(client):
    job_id = own_job(client)
    files = source_files()
    # A folder per version. A deleted or renamed model cannot be left behind.
    home = f"/Workspace/Users/{client.current_user.me().user_name}/football-ratings"
    base = f"{home}/{SCHEMA}/{version(files)}"
    upload_source(client, base, files)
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
    spec["tags"] = TAGS
    if job_id:
        client.jobs.reset(job_id, jobs.JobSettings.from_dict(spec))
    else:
        job_id = client.api_client.do("POST", "/api/2.2/jobs/create", body=spec)[
            "job_id"
        ]
    print(
        "Job deployed. Schedule present:",
        bool(client.jobs.get(job_id).settings.schedule),
    )
    return job_id


def run_job(client, minutes=60):
    job_id = deploy(client)
    run_id = client.jobs.run_now(job_id).run_id
    deadline = time.monotonic() + minutes * 60
    previous = None
    while True:
        run = client.jobs.get_run(run_id)
        status = [
            (
                t.task_key,
                t.state.life_cycle_state.value if t.state else "PENDING",
                t.state.result_state.value if t.state and t.state.result_state else "",
            )
            for t in run.tasks or []
        ]
        if status != previous:
            print(status, flush=True)
            previous = status
        state = run.state.life_cycle_state.value if run.state else "PENDING"
        result = run.state.result_state if run.state else None
        # A skipped or broken run can end without a result.
        if result or state in ENDED:
            outcome = result.value if result else state
            if outcome != "SUCCESS":
                raise LocalError(f"The job ended with {outcome}. See Jobs & Pipelines")
            return
        if time.monotonic() > deadline:
            raise LocalError(
                f"Still running after {minutes} minutes. See Jobs & Pipelines"
            )
        time.sleep(15)
