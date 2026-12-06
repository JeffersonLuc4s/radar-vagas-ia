from datetime import datetime, timezone

import httpx

from app.collectors import remotive


def test_parse_job_maps_fields(remotive_payload):
    job = remotive.parse_job(remotive_payload["jobs"][0])

    assert job.source_slug == "remotive"
    assert job.external_id == "1001"
    assert job.title == "Junior Data Engineer"
    assert job.company == "Acme Data"
    assert job.location == "Brazil"
    assert job.description == "We need Python & SQL.\nAirflow\ndbt"
    assert job.posted_at == datetime(2026, 12, 1, 10, 23, 26, tzinfo=timezone.utc)


def test_parse_job_handles_empty_optional_fields(remotive_payload):
    job = remotive.parse_job(remotive_payload["jobs"][1])

    assert job.company is None
    assert job.posted_at is None


def test_fetch_jobs_skips_invalid_items(remotive_payload):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/remote-jobs"
        return httpx.Response(200, json=remotive_payload)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        jobs = remotive.fetch_jobs(client)

    assert [j.external_id for j in jobs] == ["1001", "1002"]


def test_fetch_jobs_sends_category(remotive_payload):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["category"] = request.url.params.get("category")
        return httpx.Response(200, json={"jobs": []})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert remotive.fetch_jobs(client, category="data") == []

    assert seen["category"] == "data"
