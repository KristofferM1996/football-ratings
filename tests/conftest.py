import re
import sqlite3

import pytest

from football.data import load
from ratings import run


@pytest.fixture(scope="session")
def db():
    con = sqlite3.connect(":memory:")
    try:
        load(con)
        run(con)
        yield con
    finally:
        con.close()


def outside(html):
    """Addresses in the page, except the link to the code and the preview picture."""
    for allowed in (
        '<a href="https://github.com/KristofferM1996/football-ratings">',
        '<meta property="og:image" content="https://kristofferm1996.github.io/football-ratings/preview.png">',
    ):
        html = html.replace(allowed, "")
    return re.findall(r"https?://[^\s\"'<]+", html.replace("http://www.w3.org/", ""))
