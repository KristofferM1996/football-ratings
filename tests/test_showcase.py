import csv
import re
import xml.etree.ElementTree as ET

from football.data import ROOT
from football.showcase import TABLES, cover


def test_readme_links():
    excluded = {"raw", "output", "notes", ".venv", "Upsets.html"}
    for name in ["README.md", "METHOD.md"]:
        text = (ROOT / name).read_text(encoding="utf8")
        for url in re.findall(r"\]\(([^)]+)\)", text):
            if url.startswith("https://"):
                continue
            target = url.split("#")[0]
            assert target.split("/")[0] not in excluded
            assert (ROOT / target).exists(), url
    readme = (ROOT / "README.md").read_text(encoding="utf8")
    assert "](explore/all.csv)" in readme
    demo = "https://kristofferm1996.github.io/football-ratings/"
    assert f"[Launch interactive demo →]({demo})" in readme
    assert f"](explore/cover.svg)]({demo})" in readme


def test_searchable_rankings(db):
    for name, (where, args) in TABLES.items():
        path = ROOT / "explore" / f"{name}.csv"
        raw = path.read_bytes()
        assert len(raw) + raw.count(b"\n") < 512000
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = db.execute(
            f"SELECT rank,date,winner,observed_p FROM upsets WHERE {where} ORDER BY rank",
            args,
        )
        for row, (rank, day, winner, p) in zip(rows, expected, strict=True):
            assert row["Global rank"] == str(rank)
            assert row["Date"] == day
            assert row["Winner"] == winner
            assert row["Win chance"] == f"{p:.2%}"


def test_clickable_cover(db):
    image = (ROOT / "explore" / "cover.svg").read_text(encoding="utf8")
    assert image == cover(db)
    assert "0.45%" in ET.fromstring(image).findtext("{*}title")
    assert "Luxembourg" in image
