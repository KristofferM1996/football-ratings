"""Run the Databricks code against stand-ins, without an account or the SDK."""

import html
import re
import sys
from importlib.util import module_from_spec, spec_from_file_location
from types import ModuleType, SimpleNamespace

import pytest

import evidence
import warehouse
from football.data import ROOT


def value(name):
    return SimpleNamespace(value=name) if name else None


@pytest.fixture
def job(monkeypatch):
    service = ModuleType("databricks.sdk.service")
    service.jobs = SimpleNamespace(JobSettings=SimpleNamespace(from_dict=dict))
    service.workspace = SimpleNamespace(
        ImportFormat=SimpleNamespace(RAW="RAW"),
        ObjectType=SimpleNamespace(DIRECTORY="DIRECTORY"),
    )
    for name in ("databricks", "databricks.sdk"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    monkeypatch.setitem(sys.modules, "databricks.sdk.service", service)
    monkeypatch.delitem(sys.modules, "football_job", raising=False)
    import football_job

    monkeypatch.setattr(football_job.time, "sleep", lambda _: None)
    yield football_job
    sys.modules.pop("football_job", None)


def run(life, result=None, tasks=None):
    state = SimpleNamespace(life_cycle_state=value(life), result_state=value(result))
    return SimpleNamespace(state=state, tasks=tasks)


def client_with(runs):
    runs = iter(runs)
    return SimpleNamespace(
        jobs=SimpleNamespace(
            run_now=lambda _: SimpleNamespace(run_id=1), get_run=lambda _: next(runs)
        )
    )


@pytest.mark.parametrize(
    "life,result,message",
    [
        ("SKIPPED", None, "SKIPPED"),
        ("INTERNAL_ERROR", None, "INTERNAL_ERROR"),
        ("TERMINATED", "FAILED", "FAILED"),
    ],
)
def test_waiting_stops_when_the_job_has_ended(job, monkeypatch, life, result, message):
    monkeypatch.setattr(job, "deploy", lambda _: 1)
    with pytest.raises(warehouse.LocalError, match=message):
        job.run_job(client_with([run("PENDING"), run(life, result)]))


def test_waiting_ends_after_success_or_the_time_limit(job, monkeypatch):
    monkeypatch.setattr(job, "deploy", lambda _: 1)
    job.run_job(client_with([run("PENDING"), run("TERMINATED", "SUCCESS", [])]))
    with pytest.raises(warehouse.LocalError, match="Still running"):
        job.run_job(client_with([run("RUNNING")]), minutes=-1)


def test_someone_elses_job_stops_before_upload(job):
    other = SimpleNamespace(settings=SimpleNamespace(tags={"project": "other"}))
    # No workspace on this client. Any upload would fail with another error.
    client = SimpleNamespace(jobs=SimpleNamespace(list=lambda name: [other]))
    with pytest.raises(warehouse.LocalError, match="did not make it"):
        job.deploy(client)


def test_new_folder_when_a_file_changes(job):
    files = job.source_files()
    assert {"compute.py", "ratings.py", "dbt/dbt_project.yml"} <= files.keys()
    assert not any("profiles" in name for name in files)
    assert job.version(files) == job.version(dict(files))
    removed = {k: v for k, v in files.items() if not k.endswith("upsets.sql")}
    assert job.version(removed) != job.version(files)


def test_leftover_model_is_refused(job):
    old = SimpleNamespace(path="/base/dbt/models/old.sql", object_type="FILE")
    client = SimpleNamespace(
        workspace=SimpleNamespace(
            mkdirs=lambda _: None,
            upload=lambda *a, **k: None,
            list=lambda path, recursive: [old] if path.endswith("models") else [],
        )
    )
    with pytest.raises(warehouse.LocalError, match=r"old\.sql"):
        job.upload_source(client, "/base", {"dbt/models/new.sql": b"select 1"})


def test_compute_gives_the_local_numbers(db):
    spec = spec_from_file_location("compute", ROOT / "databricks/compute.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    compute = module.compute

    saved = {}

    class Frame:
        def __init__(self, rows):
            self.rows = rows
            self.write = self

        def format(self, _):
            return self

        mode = format

        def saveAsTable(self, name):
            saved[name] = self.rows

    rows = db.execute(
        "select date,line,home,away,neutral,hg,ag from matches"
    ).fetchall()
    spark = SimpleNamespace(
        sql=lambda _: SimpleNamespace(collect=lambda: rows),
        createDataFrame=lambda data, fields: Frame(data),
    )
    compute(spark, "s")
    for table in ("history", "forecasts", "validation"):
        assert sorted(saved[f"s.elo_{table}"]) == sorted(
            db.execute(f"select * from {table}").fetchall()
        )
    rows.pop()
    with pytest.raises(ValueError, match="Expected 50091 matches, got 50090"):
        compute(spark, "s")


def test_readable_test_names():
    def generic(name, **kwargs):
        return {"name": "x", "test_metadata": {"name": name, "kwargs": kwargs}}

    label = evidence.test_label
    assert label(generic("unique", column_name="line")) == "line is unique"
    assert label(generic("not_null", column_name="line")) == "line is not null"
    assert (
        label(generic("accepted_values", column_name="neutral", values=[0, 1]))
        == "neutral is one of 0, 1"
    )
    assert (
        label(generic("relationships", column_name="team", to="ref('teams')"))
        == "team exists in teams"
    )
    assert label({"name": "zero_sum"}) == "zero sum"


def test_catalogue_shows_the_current_sql():
    page = (ROOT / "docs/dbt/index.html").read_text(encoding="utf8")
    for path in (ROOT / "dbt/models").rglob("*.sql"):
        article = page.split(f'<article id="{path.stem}">')[1].split("</article>")[0]
        shown = html.unescape(re.search(r"<pre>(.*?)</pre>", article, re.S)[1])
        assert shown.split("\n") == path.read_text(encoding="utf8").strip().split("\n")


def test_messages_from_this_project_are_shown(monkeypatch, tmp_path):
    (tmp_path / "football").mkdir()
    (tmp_path / "football/checksums.txt").write_text("")
    monkeypatch.setattr(warehouse, "ROOT", tmp_path)
    with pytest.raises(warehouse.LocalError, match="--download first"):
        warehouse.verified_files()
    monkeypatch.setattr(warehouse.shutil, "which", lambda _: None)
    with pytest.raises(warehouse.LocalError, match="Cannot find dbt"):
        warehouse.program("dbt")
    assert warehouse.dbt_command(["--no-use-colors", "build"]) == "build"


def test_local_nan_is_a_difference():
    from reconcile import differences

    good = (1, "Home", 1.0)
    assert differences([(1, "Home", float("nan"))], [good])[1] == 1
