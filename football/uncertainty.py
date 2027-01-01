"""Resample whole calendar months, keeping models and fixtures paired."""

from random import Random
from statistics import quantiles


def interval(months, repeats=5000):
    rng = Random(1872)
    samples = []
    for _ in range(repeats):
        blocks = rng.choices(months, k=len(months))
        samples.append(sum(d for d, _ in blocks) / sum(n for _, n in blocks))
    cuts = quantiles(samples, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def compare(db):
    db.execute("""CREATE TABLE uncertainty(
        reference TEXT, candidate TEXT, months INTEGER, games INTEGER,
        loss_reduction REAL, low REAL, high REAL,
        PRIMARY KEY(reference,candidate))""")
    for reference, candidate in [
        ("Venue", "Elo"),
        ("Last ten", "Elo"),
        ("Elo", "Adaptive"),
    ]:
        months = db.execute(
            """
            SELECT substr(r.date,1,7) month,
                   sum(b.loss - CASE WHEN ?='Adaptive' THEN -ln(r.observed_p)
                                     ELSE e.loss END), count(*)
            FROM draw_replay r
            JOIN scores b ON b.line=r.line AND b.model=?
            JOIN scores e ON e.line=r.line AND e.model='Elo'
            GROUP BY month ORDER BY month""",
            (candidate, reference),
        ).fetchall()
        pairs = [(delta, n) for _, delta, n in months]
        games = sum(n for _, n in pairs)
        reduction = sum(d for d, _ in pairs) / games
        db.execute(
            "INSERT INTO uncertainty VALUES (?,?,?,?,?,?,?)",
            (reference, candidate, len(months), games, reduction, *interval(pairs)),
        )
    db.commit()
