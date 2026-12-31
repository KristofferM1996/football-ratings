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
