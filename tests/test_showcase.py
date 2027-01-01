import csv
import re
import xml.etree.ElementTree as ET

import pytest

from football.data import ROOT
from football.showcase import TABLES, cover

DEMO = "https://kristofferm1996.github.io/football-ratings/"


def anchors(path):
    text = path.read_text(encoding="utf8")
    if path.suffix == ".html":
        return set(re.findall(r'id=["\']([^"\']+)', text))
    titles = re.findall(r"^#+ (.+)$", text, re.M)
    # GitHub's rule: small letters, no punctuation, and a hyphen for each space.
    return {re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-") for t in titles}


@pytest.mark.parametrize("name", ["README.md", "METHOD.md", "DATABRICKS.md"])
def test_links(name):
    excluded = {"raw", "output", "notes", ".venv"}
    text = (ROOT / name).read_text(encoding="utf8")
    for url in re.findall(r"\]\(([^)]+)\)", text):
        if url.startswith(DEMO):
            page, _, anchor = url.removeprefix(DEMO).partition("#")
            page = "docs/" + (page + "index.html" if page in ("", "dbt/") else page)
        elif url.startswith("https://"):
            continue
        else:
            page, _, anchor = url.partition("#")
        path = ROOT / (page or name)
        assert page.split("/")[0] not in excluded
        assert path.exists(), url
        # Links to matches and lists are read by the page's own script.
        if anchor and not re.match(r"match-\d+$|misses$|team=", anchor):
            assert anchor in anchors(path), url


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
