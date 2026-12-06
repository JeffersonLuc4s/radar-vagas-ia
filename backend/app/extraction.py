"""Structured data extraction from job postings with Claude Haiku.

The model answers with JSON that must match `JobExtraction` (structured
outputs), and the SDK validates it with Pydantic before we ever see it.
"""

from dataclasses import dataclass
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-haiku-5-5"
# Bump when SYSTEM_PROMPT or JobExtraction changes, so old rows can be told apart.
PROMPT_VERSION = "v1"

Seniority = Literal["intern", "junior", "mid", "senior", "lead", "unknown"]
WorkMode = Literal["remote", "hybrid", "onsite", "unknown"]
EnglishLevel = Literal["none", "basic", "intermediate", "advanced", "fluent", "unknown"]
SalaryPeriod = Literal["hour", "month", "year"]


class Skill(BaseModel):
    name: str = Field(description="Canonical skill name, lowercase, e.g. 'python', 'sql', 'aws', 'pytorch'")
    required: bool = Field(description="false when the posting lists it as nice-to-have")


class JobExtraction(BaseModel):
    seniority: Seniority
    work_mode: WorkMode
    english_level: EnglishLevel
    salary_min: float | None = Field(description="null when the posting gives no salary")
    salary_max: float | None
    salary_currency: str | None = Field(description="ISO 4217 code such as BRL, USD, EUR")
    salary_period: SalaryPeriod | None
    is_data_ai: bool = Field(description="true for data, analytics, ML, AI or data engineering roles")
    skills: list[Skill]


SYSTEM_PROMPT = """\
You extract structured data from tech job postings for a job-market dashboard.
Postings may be in Portuguese, English or Spanish.

Rules:
- Use only what the posting states or clearly implies. When a field is not
  stated, use "unknown" (or null for salary fields) instead of guessing.
- seniority: "intern" for internships/estágio; "junior" for entry level/júnior;
  "mid" for pleno/mid-level; "senior" for sênior; "lead" for lead, staff,
  principal or manager roles.
- english_level: the English the candidate needs. A posting written in English
  for an international team implies at least "advanced" unless it says otherwise.
- salary: numbers only, without thousands separators. If a single value is
  given, use it as both min and max.
- skills: technologies, languages, frameworks, tools and cloud platforms
  (not soft skills). Use short canonical lowercase names: "javascript" not
  "JS", "postgresql" not "Postgres", "aws" not "Amazon Web Services".
  List each skill once.
"""


@dataclass
class ExtractionResult:
    data: JobExtraction
    input_tokens: int
    output_tokens: int


class ExtractionError(Exception):
    """The model did not return a usable extraction for this posting."""


def build_user_message(title: str, company: str | None, location: str | None, description: str) -> str:
    return (
        f"Title: {title}\n"
        f"Company: {company or 'not informed'}\n"
        f"Location: {location or 'not informed'}\n\n"
        f"Description:\n{description}"
    )


def normalize_skills(skills: list[Skill]) -> list[Skill]:
    """Lowercase, trim and drop repeated names (keeping 'required' if any copy says so)."""
    merged: dict[str, bool] = {}
    for skill in skills:
        name = " ".join(skill.name.lower().split())
        if name:
            merged[name] = merged.get(name, False) or skill.required
    return [Skill(name=name, required=required) for name, required in merged.items()]


def extract_job(
    client: anthropic.Anthropic,
    title: str,
    company: str | None,
    location: str | None,
    description: str,
) -> ExtractionResult:
    response = client.messages.parse(
        model=MODEL,
        max_tokens=4096,  # room for some thinking plus the JSON answer
        output_config={"effort": "low"},  # simple task: think little, spend little
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_user_message(title, company, location, description)}],
        output_format=JobExtraction,
    )

    if response.stop_reason == "refusal":
        raise ExtractionError("model declined to process this posting")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("answer was cut off by max_tokens")
    if response.parsed_output is None:
        raise ExtractionError(f"no parsed output (stop_reason={response.stop_reason})")

    data = response.parsed_output
    data.skills = normalize_skills(data.skills)
    return ExtractionResult(
        data=data,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
