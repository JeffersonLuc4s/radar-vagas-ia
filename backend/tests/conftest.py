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

    conn = psycopg.connect(url)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()
