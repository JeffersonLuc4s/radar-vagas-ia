import pytest

from app import db
from app.collectors import remotive

pytestmark = pytest.mark.db


def test_save_jobs_inserts_once(db_conn, remotive_payload):
    jobs = [remotive.parse_job(item) for item in remotive_payload["jobs"][:2]]

    assert db.save_jobs(db_conn, jobs) == 2
    # Second run with the same jobs: nothing new.
    assert db.save_jobs(db_conn, jobs) == 0

    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT j.external_id, length(j.content_hash)
            FROM jobs j
            JOIN sources s ON s.id = j.source_id
            WHERE s.slug = 'remotive'
            ORDER BY j.external_id
            """
        )
        assert cur.fetchall() == [("1001", 64), ("1002", 64)]
