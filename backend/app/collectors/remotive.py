"""Collector for the Remotive public API.

Terms (https://github.com/remotive-com/remote-jobs-api):
- link back to the job URL on Remotive and name Remotive as the source;
- at most ~4 requests per day (more than 2 per minute get blocked);
- do not resubmit jobs to other job boards.
Listings in the free API are delayed by 24 hours.
"""

from datetime import datetime, timezone

import httpx

from app.models import RawJob
from app.text import html_to_text

API_URL = "https://remotive.com/api/remote-jobs"
SOURCE_SLUG = "remotive"


def parse_job(item: dict) -> RawJob:
    """Turn one item of the API's `jobs` list into a RawJob."""
    posted_at = None
    if item.get("publication_date"):
        # The API sends naive ISO dates; we treat them as UTC.
        posted_at = datetime.fromisoformat(item["publication_date"]).replace(tzinfo=timezone.utc)

    return RawJob(
        source_slug=SOURCE_SLUG,
        external_id=str(item["id"]),
        url=item["url"],
        title=item["title"].strip(),
        company=(item.get("company_name") or "").strip() or None,
        location=(item.get("candidate_required_location") or "").strip() or None,
        description=html_to_text(item.get("description") or ""),
        posted_at=posted_at,
    )


def fetch_jobs(client: httpx.Client, category: str | None = None) -> list[RawJob]:
    """Download all current jobs (optionally one category) in a single request."""
    params = {"category": category} if category else {}
    response = client.get(API_URL, params=params, timeout=60)
    response.raise_for_status()

    jobs: list[RawJob] = []
    for item in response.json().get("jobs", []):
        try:
            jobs.append(parse_job(item))
        except (KeyError, ValueError):
            # One malformed posting must not stop the whole run.
            # pydantic.ValidationError is a subclass of ValueError.
            continue
    return jobs
