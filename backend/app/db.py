"""Database access with hand-written SQL (psycopg 3)."""

import os

import psycopg

from app.models import RawJob
from app.text import content_hash

# ON CONFLICT ... DO NOTHING: if this source already gave us this job id,
# skip it silently. RETURNING id only returns a row when it was really inserted.
INSERT_JOB_SQL = """
INSERT INTO jobs (source_id, external_id, url, title, company, location,
                  description, posted_at, content_hash)
SELECT s.id, %(external_id)s, %(url)s, %(title)s, %(company)s, %(location)s,
       %(description)s, %(posted_at)s, %(content_hash)s
FROM sources s
WHERE s.slug = %(source_slug)s
ON CONFLICT (source_id, external_id) DO NOTHING
RETURNING id
"""


def connect(url: str | None = None) -> psycopg.Connection:
    return psycopg.connect(url or os.environ["DATABASE_URL"])


def save_jobs(conn: psycopg.Connection, jobs: list[RawJob]) -> int:
    """Insert jobs, ignoring ones already stored. Returns how many were new."""
    inserted = 0
    with conn.transaction(), conn.cursor() as cur:
        for job in jobs:
            cur.execute(
                INSERT_JOB_SQL,
                {
                    "source_slug": job.source_slug,
                    "external_id": job.external_id,
                    "url": str(job.url),
                    "title": job.title,
                    "company": job.company,
                    "location": job.location,
                    "description": job.description,
                    "posted_at": job.posted_at,
                    "content_hash": content_hash(job.title, job.company, job.description),
                },
            )
            if cur.fetchone() is not None:
                inserted += 1
    return inserted
