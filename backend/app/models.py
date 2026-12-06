"""Data shapes shared by collectors and the database layer."""

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class RawJob(BaseModel):
    """A job posting as collected from a source, before any LLM processing."""

    source_slug: str
    external_id: str
    url: HttpUrl
    title: str = Field(min_length=1)
    company: str | None = None
    location: str | None = None
    description: str = Field(min_length=1)  # plain text, HTML already stripped
    posted_at: datetime | None = None
