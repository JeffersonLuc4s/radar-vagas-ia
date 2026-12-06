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


def test_extraction_cache_by_hash(db_conn, remotive_payload):
    from app.extraction import ExtractionResult, JobExtraction

    jobs = [remotive.parse_job(item) for item in remotive_payload["jobs"][:2]]
    db.save_jobs(db_conn, jobs)

    pending = db.pending_jobs(db_conn, limit=10)
    assert {p.title for p in pending} == {"Junior Data Engineer", "ML Engineer"}

    data = JobExtraction.model_validate({
        "seniority": "junior", "work_mode": "remote", "english_level": "unknown",
        "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
        "is_data_ai": True,
        "skills": [{"name": "python", "required": True}, {"name": "dbt", "required": False}],
    })
    first = pending[0]
    db.save_extraction(db_conn, first.content_hash, ExtractionResult(data, 800, 150), "test-model", "v1")

    # The extracted hash is no longer pending: it will never be paid for again.
    remaining = db.pending_jobs(db_conn, limit=10)
    assert [p.content_hash for p in remaining] == [p.content_hash for p in pending[1:]]

    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT s.name, es.required
            FROM extraction_skills es
            JOIN skills s ON s.id = es.skill_id
            WHERE es.content_hash = %s
            ORDER BY s.name
            """,
            (first.content_hash,),
        )
        assert cur.fetchall() == [("dbt", False), ("python", True)]
