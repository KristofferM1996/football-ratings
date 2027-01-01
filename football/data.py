import csv
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
REV = "ca84241bb3eed854a1956a2fab442fe4daad40dd"
HEADERS = {
    "results": "date home_team away_team home_score away_score tournament city country neutral",
    "former_names": "current former start_date end_date",
    "goalscorers": "date home_team away_team team scorer minute own_goal penalty assist",
    "shootouts": "date home_team away_team winner first_shooter",
}


def load(db, download=False):
    if not download and any(
        not (ROOT / "raw" / f"{name}.csv").exists() for name in HEADERS
    ):
        raise FileNotFoundError(
            "Missing source data. Run python ratings.py --download first."
        )
    raw = ROOT / "raw"
    raw.mkdir(exist_ok=True)
    hashes = dict(
        line.split()
        for line in (ROOT / "football" / "checksums.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    counts = {}
    db.execute("PRAGMA foreign_keys=ON")
    for name, header in HEADERS.items():
        path = raw / f"{name}.csv"
        if download:
            url = f"https://raw.githubusercontent.com/martj42/international_results/{REV}/{path.name}"
            with urlopen(url, timeout=60) as response:
                content = response.read()
        else:
            content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != hashes[path.name]:
            raise ValueError(f"Checksum mismatch: {name}")
        if download:
            # Never leave a partially written source file after interruption.
            pending = path.with_suffix(".csv.part")
            pending.write_bytes(content)
            pending.replace(path)
        fields = header.split()
        db.execute(f"CREATE TABLE {name}(line INTEGER PRIMARY KEY,{','.join(fields)})")
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, strict=True)
            if next(reader, None) != fields:
                raise ValueError(f"Unexpected header: {name}")
            rows = []
            for i, row in enumerate(reader, 2):
                if len(row) != len(fields):
                    raise ValueError(f"Unexpected number of fields: {name}, line {i}")
                values = (x.strip() for x in row)
                rows.append((i, *(None if x in ("", "NA") else x for x in values)))
        db.executemany(
            f"INSERT INTO {name} VALUES ({','.join('?' * (len(fields) + 1))})", rows
        )
        counts[name] = len(rows)
        if db.execute(f"SELECT count(*) FROM {name}").fetchone()[0] != len(rows):
            raise ValueError(f"Row count mismatch: {name}")
    db.executescript((ROOT / "sql" / "checks.sql").read_text(encoding="utf-8"))
    if (
        db.execute("SELECT count(*) FROM matches").fetchone()[0]
        + db.execute("SELECT count(*) FROM issues WHERE source='results'").fetchone()[0]
        != counts["results"]
    ):
        raise ValueError("Unaccounted match records")
    return counts
