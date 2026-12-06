import json
import os
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def remotive_payload() -> dict:
    return json.loads((FIXTURES / "remotive_sample.json").read_text(encoding="utf-8"))


@pytest.fixture
def db_conn():
    """A connection whose changes are rolled back after each test."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL not set: start Postgres with docker compose")
    import psycopg

    with psycopg.connect(url) as conn:
        # Outer transaction that is always rolled back. Code under test that
        # opens conn.transaction() gets a savepoint inside it, so nothing is
        # ever committed to the database.
        with conn.transaction(force_rollback=True):
            yield conn
