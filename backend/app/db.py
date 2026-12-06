"""Database access with hand-written SQL (psycopg 3)."""

import os
from dataclasses import dataclass

import psycopg
from psycopg.types.json import Jsonb

from app.extraction import ExtractionResult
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


# Jobs whose content was never sent to the LLM. One row per distinct hash,
# so two copies of the same posting cost a single extraction.
PENDING_SQL = """
SELECT DISTINCT ON (j.content_hash)
       j.content_hash, j.title, j.company, j.location, j.description
FROM jobs j
WHERE j.duplicate_of IS NULL
  AND NOT EXISTS (SELECT 1 FROM extractions e WHERE e.content_hash = j.content_hash)
ORDER BY j.content_hash, j.id
LIMIT %(limit)s
"""

INSERT_EXTRACTION_SQL = """
INSERT INTO extractions (content_hash, model, prompt_version, seniority, work_mode,
                         english_level, salary_min, salary_max, salary_currency,
                         salary_period, is_data_ai, raw, input_tokens, output_tokens)
VALUES (%(content_hash)s, %(model)s, %(prompt_version)s, %(seniority)s, %(work_mode)s,
        %(english_level)s, %(salary_min)s, %(salary_max)s, %(salary_currency)s,
        %(salary_period)s, %(is_data_ai)s, %(raw)s, %(input_tokens)s, %(output_tokens)s)
ON CONFLICT (content_hash) DO NOTHING
"""

# DO UPDATE (a no-op) instead of DO NOTHING so RETURNING also gives back
# the id of a skill that already existed.
UPSERT_SKILL_SQL = """
INSERT INTO skills (name) VALUES (%(name)s)
ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
RETURNING id
"""

INSERT_EXTRACTION_SKILL_SQL = """
INSERT INTO extraction_skills (content_hash, skill_id, required)
VALUES (%(content_hash)s, %(skill_id)s, %(required)s)
ON CONFLICT DO NOTHING
"""


@dataclass
class PendingJob:
    content_hash: str
    title: str
    company: str | None
    location: str | None
    description: str


def pending_jobs(conn: psycopg.Connection, limit: int) -> list[PendingJob]:
    with conn.cursor() as cur:
        cur.execute(PENDING_SQL, {"limit": limit})
        return [PendingJob(*row) for row in cur.fetchall()]


def save_extraction(
    conn: psycopg.Connection,
    content_hash: str,
    result: ExtractionResult,
    model: str,
    prompt_version: str,
) -> None:
    """Store one extraction and its skills atomically."""
    data = result.data
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            INSERT_EXTRACTION_SQL,
            {
                "content_hash": content_hash,
                "model": model,
                "prompt_version": prompt_version,
                "seniority": data.seniority,
                "work_mode": data.work_mode,
                "english_level": data.english_level,
                "salary_min": data.salary_min,
                "salary_max": data.salary_max,
                "salary_currency": (data.salary_currency or "").upper()[:3] or None,
                "salary_period": data.salary_period,
                "is_data_ai": data.is_data_ai,
                "raw": Jsonb(data.model_dump()),
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
            },
        )
        for skill in data.skills:
            cur.execute(UPSERT_SKILL_SQL, {"name": skill.name})
            (skill_id,) = cur.fetchone()
            cur.execute(
                INSERT_EXTRACTION_SKILL_SQL,
                {"content_hash": content_hash, "skill_id": skill_id, "required": skill.required},
            )
