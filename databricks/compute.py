"""Run the application's ordered replay on a serverless Python task."""

import sqlite3
import sys
from pathlib import Path


def compute(spark, schema):
    from ratings import MATCHES, select_and_replay

    tables = {
        "history": "line INT, team STRING, before DOUBLE, change DOUBLE, day_end DOUBLE",
        "forecasts": "line INT, model STRING, actual INT, p_home DOUBLE, p_draw DOUBLE, p_away DOUBLE",
        "validation": "loss DOUBLE, k INT, bonus INT, draw DOUBLE",
    }
    db = sqlite3.connect(":memory:")
    db.execute(
        "create table matches(date text,line int,home text,away text,neutral int,hg int,ag int)"
    )
    rows = spark.sql(
        f"select cast(date as string),line,home,away,neutral,hg,ag from {schema}.int_matches"
    ).collect()
    if len(rows) != MATCHES:
        raise ValueError(f"Expected {MATCHES} matches, got {len(rows)}")
    db.executemany("insert into matches values (?,?,?,?,?,?,?)", rows)
    for table in ("history", "forecasts"):
        db.execute(f"create table {table} ({tables[table]})")
    select_and_replay(db)
    for table, fields in tables.items():
        data = db.execute(f"select * from {table}").fetchall()
        spark.createDataFrame(data, fields).write.format("delta").mode(
            "overwrite"
        ).saveAsTable(f"{schema}.elo_{table}")
    db.close()


if __name__ == "__main__":
    from pyspark.sql import SparkSession

    sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else str(Path.cwd()))
    if sys.argv[1] not in ("football_ratings", "football_rebuild"):
        raise ValueError("Unexpected schema")
    compute(SparkSession.builder.getOrCreate(), "workspace." + sys.argv[1])
