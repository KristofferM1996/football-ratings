"""Opt-in Databricks commands. No dependency from the SQLite pipeline."""

import argparse
import hashlib
import io
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from football.data import HEADERS, ROOT

PRIVATE = ROOT / ".private"
PROFILE = "football"
SCHEMA = os.getenv("FOOTBALL_SCHEMA", "football_ratings")
if SCHEMA not in ("football_ratings", "football_rebuild"):
    raise ValueError("Unexpected schema")


class LocalError(RuntimeError):
    """A message written in this project, with nothing private in it."""


def program(name):
    path = shutil.which(name)
    if not path:
        raise LocalError(f"Cannot find {name}. See the install steps in DATABRICKS.md")
    return path


def environment():
    PRIVATE.mkdir(exist_ok=True)
    os.environ.update(
        DATABRICKS_CONFIG_FILE=str(PRIVATE / ".databrickscfg"),
        DATABRICKS_CLI_DO_NOT_TRACK="true",
        USERPROFILE=str(PRIVATE),
        HOME=str(PRIVATE),
        DBT_SEND_ANONYMOUS_USAGE_STATS="false",
        DBT_LOG_PATH=str(PRIVATE / "logs"),
        DBT_TARGET_PATH=str(PRIVATE / "target"),
        DBT_PROFILES_DIR=str(PRIVATE),
        PATH=os.pathsep.join(
            (str(PRIVATE / "cli"), str(Path(sys.executable).parent), os.environ["PATH"])
        ),
    )


def verified_files():
    checksums = dict(
        row.split()
        for row in (ROOT / "football/checksums.txt").read_text().splitlines()
    )
    files = {}
    for name, header in HEADERS.items():
        path = ROOT / "raw" / f"{name}.csv"
        if not path.exists():
            raise LocalError("Missing source data. Run ratings.py --download first")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != checksums[path.name]:
            raise LocalError(f"Unexpected snapshot: {path.name}")
        if content.splitlines()[0].decode("utf-8").split(",") != header.split():
            raise LocalError(f"Unexpected fields: {path.name}")
        files[path.name] = content
    return files


def workspace():
    from databricks.sdk import WorkspaceClient

    return WorkspaceClient(profile=PROFILE)


def inspect_workspace(client):
    client.current_user.me()
    print("OAuth connection verified.")
    warehouses = list(client.warehouses.list())
    for w in warehouses:
        print(
            "Warehouse size:",
            w.cluster_size,
            "serverless:",
            w.enable_serverless_compute,
        )
    print("Warehouse count:", len(warehouses))
    print(
        "Default workspace catalog available:",
        any(c.name == "workspace" for c in client.catalogs.list()),
    )


def select_warehouse(client):
    warehouses = list(client.warehouses.list())
    if (
        len(warehouses) != 1
        or warehouses[0].cluster_size.lower() != "2x-small"
        or not warehouses[0].enable_serverless_compute
    ):
        raise LocalError("Expected a single 2X-Small serverless warehouse")
    return warehouses[0]


def upload(client):
    from databricks.sdk.errors import NotFound
    from databricks.sdk.service.catalog import VolumeType

    files = verified_files()
    catalog = "workspace"
    client.catalogs.get(catalog)
    name = f"{catalog}.{SCHEMA}"
    marker = "Football Ratings | pinned open match data"
    try:
        schema = client.schemas.get(name)
    except NotFound:
        schema = client.schemas.create(SCHEMA, catalog, comment=marker)
    if schema.comment != marker:
        raise LocalError("The schema exists, but this project did not make it")
    try:
        volume = client.volumes.read(f"{name}.snapshot")
    except NotFound:
        volume = client.volumes.create(
            catalog, SCHEMA, "snapshot", VolumeType.MANAGED, comment=marker
        )
    if volume.comment != marker:
        raise LocalError("The volume exists, but this project did not make it")
    for filename, content in files.items():
        path = f"/Volumes/{catalog}/{SCHEMA}/snapshot/{filename}"
        client.files.upload(path, io.BytesIO(content), overwrite=True)
        with client.files.download(path).contents as remote:
            if remote.read() != content:
                raise LocalError(f"The uploaded {filename} differs from the local file")
        print(filename, "verified in Unity Catalog")


def dbt_command(args):
    """The first known command. Global flags may come before it."""
    known = ("build", "test", "run", "parse", "compile", "run-operation", "debug", "ls")
    return next((arg for arg in args if arg in known), args[0])


def run_dbt(client, args):
    command = dbt_command(args)
    wh = select_warehouse(client)
    # Resolve a short-lived OAuth credential at invocation. Never write it to YAML.
    env = os.environ.copy()
    env.update(
        FOOTBALL_CATALOG="workspace",
        FOOTBALL_SCHEMA=SCHEMA,
        DBT_ENV_SECRET_FOOTBALL_HOST=client.config.host.removeprefix("https://").rstrip(
            "/"
        ),
        DBT_ENV_SECRET_FOOTBALL_HTTP_PATH=f"/sql/1.0/warehouses/{wh.id}",
        DBT_ENV_SECRET_FOOTBALL_OAUTH=client.config.authenticate()[
            "Authorization"
        ].split(" ", 1)[1],
    )
    shutil.copyfile(ROOT / "dbt/profiles.yml.example", PRIVATE / "profiles.yml")
    results = PRIVATE / "target/run_results.json"
    previous = results.stat().st_mtime_ns if results.exists() else None
    with (PRIVATE / "dbt-console.log").open("wb") as log:
        result = subprocess.run(
            [program("dbt"), *args],
            cwd=ROOT / "dbt",
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    print("dbt", command, "exit", result.returncode)
    if (
        results.exists()
        and results.stat().st_mtime_ns != previous
        and command in ("build", "test")
    ):
        rows = json.loads(results.read_bytes())["results"]
        print(
            "Models built",
            sum(r["status"] == "success" for r in rows),
            "Tests passed",
            sum(r["status"] == "pass" for r in rows),
        )
        for row in rows:
            if row["status"] in ("error", "fail"):
                print(row["unique_id"].split(".")[2], row["status"], row["failures"])
    if result.returncode:
        raise SystemExit(result.returncode)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "inspect",
            "upload",
            "dbt",
            "verify",
            "job",
            "compare",
            "docs",
            "login",
        ],
    )
    parser.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.command == "verify":
        print("Verified input files:", len(verified_files()))
        return
    environment()
    if args.command == "login":
        # The first login asks for the workspace address, so its output must be visible.
        result = subprocess.run(
            [
                program("databricks"),
                "auth",
                "login",
                "--profile",
                PROFILE,
                "--timeout",
                "20m",
                *args.args,
            ],
        )
        if result.returncode:
            raise LocalError("OAuth login failed")
    client = workspace()
    if args.command in ("inspect", "login"):
        inspect_workspace(client)
    elif args.command == "upload":
        select_warehouse(client)
        upload(client)
    elif args.command == "job":
        from football_job import run_job

        select_warehouse(client)
        upload(client)
        run_job(client)
    elif args.command == "compare":
        from reconcile import compare

        compare(client)
    elif args.command == "docs":
        from evidence import render

        render(client)
    elif args.command == "dbt":
        run_dbt(client, args.args or ["build"])


if __name__ == "__main__":
    # Other files import this one by name. Let them share the same LocalError.
    sys.modules["warehouse"] = sys.modules["__main__"]
    logging.disable(logging.CRITICAL)
    try:
        main()
    except LocalError as exc:
        print("Operation failed:", exc)
        raise SystemExit(1) from None
    except Exception as exc:
        # Workspace errors can contain private URLs and account details.
        print("Operation failed:", type(exc).__name__)
        raise SystemExit(1) from None
