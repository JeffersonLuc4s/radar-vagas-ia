from types import SimpleNamespace

import pytest

from app.extraction import (
    ExtractionError,
    JobExtraction,
    Skill,
    build_user_message,
    extract_job,
    normalize_skills,
)


def make_extraction(**overrides) -> JobExtraction:
    data = {
        "seniority": "junior",
        "work_mode": "remote",
        "english_level": "intermediate",
        "salary_min": 4000,
        "salary_max": 6000,
        "salary_currency": "BRL",
        "salary_period": "month",
        "is_data_ai": True,
        "skills": [{"name": "Python", "required": True}, {"name": "sql", "required": True}],
    }
    data.update(overrides)
    return JobExtraction.model_validate(data)


class FakeMessages:
    """Stands in for client.messages so tests never call the real API."""

    def __init__(self, response):
        self.response = response
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def fake_client(stop_reason="end_turn", parsed_output=None):
    response = SimpleNamespace(
        stop_reason=stop_reason,
        parsed_output=parsed_output,
        usage=SimpleNamespace(input_tokens=800, output_tokens=150),
    )
    return SimpleNamespace(messages=FakeMessages(response))


def test_schema_rejects_unknown_seniority():
    with pytest.raises(ValueError):
        make_extraction(seniority="guru")


def test_normalize_skills_merges_case_and_spaces():
    skills = normalize_skills([
        Skill(name="Python", required=False),
        Skill(name=" python ", required=True),
        Skill(name="Machine  Learning", required=False),
        Skill(name="  ", required=True),
    ])
    assert skills == [
        Skill(name="python", required=True),
        Skill(name="machine learning", required=False),
    ]


def test_build_user_message_fills_missing_fields():
    message = build_user_message("Data Analyst", None, None, "SQL e Power BI")
    assert "Company: not informed" in message
    assert message.endswith("SQL e Power BI")


def test_extract_job_returns_data_and_usage():
    client = fake_client(parsed_output=make_extraction())

    result = extract_job(client, "Engenheiro de Dados Jr", "Acme", "Brasil", "Python e SQL")

    assert result.data.seniority == "junior"
    assert [s.name for s in result.data.skills] == ["python", "sql"]
    assert (result.input_tokens, result.output_tokens) == (800, 150)
    call = client.messages.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert call["output_format"] is JobExtraction


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_extract_job_raises_on_unusable_stop(stop_reason):
    client = fake_client(stop_reason=stop_reason, parsed_output=make_extraction())
    with pytest.raises(ExtractionError):
        extract_job(client, "x", None, None, "y")


def test_extract_job_raises_without_parsed_output():
    with pytest.raises(ExtractionError):
        extract_job(fake_client(parsed_output=None), "x", None, None, "y")
