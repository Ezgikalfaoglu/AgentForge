
"""Requirements Analyst tests.

Owner: Azra
Task: GA-02
"""

import json

import pytest

from backend.agents.analyst import AnalystAgent
from backend.agents.base import AgentOutputError
from backend.core.llm import LLMResponse
from backend.schemas.models import ProjectRequest, Requirements


class FakeLLM:
    """Returns predefined responses without calling a real LLM."""

    name = "fake-llm"

    def __init__(self, responses: list[str]):
        self.responses = responses
        self.calls = 0

    def chat(
        self, agent: str, system: str, user: str
    ) -> LLMResponse:

        if self.calls >= len(self.responses):
            raise AssertionError(
                "Unexpected additional LLM call."
            )

        response = self.responses[self.calls]
        self.calls += 1

        return LLMResponse(text=response)


def valid_payload(story_count: int = 3) -> dict:
    """Creates a valid Requirements payload for tests."""

    return {
        "summary": "A simple calculator.",
        "assumptions": [
            "The calculator accepts two numeric operands."
        ],
        "stories": [
            {
                "id": f"US-{i}",
                "story": (
                    f"As a user, I want operation {i}, "
                    "so that I can calculate a result."
                ),
                "acceptance_criteria": [
                    {
                        "id": f"US-{i}.1",
                        "text": (
                            f"Given operands {i} and 2, "
                            f"addition returns {i + 2}."
                        ),
                    }
                ],
            }
            for i in range(1, story_count + 1)
        ],
    }


@pytest.fixture
def request_data():
    return ProjectRequest(
        description="Build a simple calculator module."
    )


def test_analyst_returns_valid_requirements(request_data):
    llm = FakeLLM([
        json.dumps(valid_payload())
    ])

    agent = AnalystAgent(llm)
    result = agent.run(request_data)

    assert isinstance(result, Requirements)
    assert len(result.stories) == 3

    assert result.criterion_ids() == [
        "US-1.1",
        "US-2.1",
        "US-3.1",
    ]

    assert llm.calls == 1
    assert agent.last_attempts == 1


def test_invalid_json_retries_once(request_data):
    llm = FakeLLM([
        "This is not valid JSON.",
        json.dumps(valid_payload()),
    ])

    agent = AnalystAgent(llm)
    result = agent.run(request_data)

    assert isinstance(result, Requirements)
    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_invalid_json_after_retry_raises_error(request_data):
    llm = FakeLLM([
        "Invalid JSON",
        "Still invalid JSON",
    ])

    agent = AnalystAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(request_data)

    assert llm.calls == 2
    assert agent.last_attempts == 2


@pytest.mark.parametrize(
    "invalid_case",
    [
        "missing_criteria",
        "invalid_story_id",
        "invalid_criterion_id",
        "empty_criterion",
        "too_few_stories",
        "too_many_stories",
    ],
)
def test_invalid_requirements_retries_once(
    request_data, invalid_case
):
    invalid = valid_payload()

    if invalid_case == "missing_criteria":
        invalid["stories"][0]["acceptance_criteria"] = []

    elif invalid_case == "invalid_story_id":
        invalid["stories"][0]["id"] = "STORY-1"

    elif invalid_case == "invalid_criterion_id":
        invalid["stories"][0]["acceptance_criteria"][0][
            "id"
        ] = "US-1.abc"

    elif invalid_case == "empty_criterion":
        invalid["stories"][0]["acceptance_criteria"][0][
            "text"
        ] = "   "

    elif invalid_case == "too_few_stories":
        invalid = valid_payload(2)

    elif invalid_case == "too_many_stories":
        invalid = valid_payload(8)

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(valid_payload()),
    ])

    agent = AnalystAgent(llm)
    result = agent.run(request_data)

    assert isinstance(result, Requirements)
    assert len(result.stories) == 3
    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_invalid_requirements_after_retry_raises_error(
    request_data
):
    invalid = valid_payload()
    invalid["stories"][0]["acceptance_criteria"] = []

    llm = FakeLLM([
        json.dumps(invalid),
        json.dumps(invalid),
    ])

    agent = AnalystAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.run(request_data)

    assert llm.calls == 2
    assert agent.last_attempts == 2


@pytest.mark.parametrize("story_count", [3, 4, 5, 6, 7])
def test_valid_story_count_boundaries(
    request_data, story_count
):
    llm = FakeLLM([
        json.dumps(valid_payload(story_count))
    ])

    agent = AnalystAgent(llm)
    result = agent.run(request_data)

    assert len(result.stories) == story_count
    assert llm.calls == 1


def test_testable_acceptance_criteria_are_preserved(
    request_data
):
    payload = valid_payload()

    llm = FakeLLM([
        json.dumps(payload)
    ])

    agent = AnalystAgent(llm)
    result = agent.run(request_data)

    for index, story in enumerate(
        result.stories, start=1
    ):
        criterion = story.acceptance_criteria[0]

        assert criterion.text == (
            f"Given operands {index} and 2, "
            f"addition returns {index + 2}."
        )

    assert llm.calls == 1


def test_analyst_prompt_requires_testable_criteria():
    llm = FakeLLM([])
    agent = AnalystAgent(llm)

    prompt = agent.system_prompt().lower()

    assert "3 to 7 user stories" in prompt
    assert "expected observable result" in prompt
    assert "unit test" in prompt
    assert "assumptions" in prompt
    assert "json" in prompt

    assert llm.calls == 0


def test_required_interface_is_preserved_when_model_omits_it():
    contract = (
        "Required interface (file and function names must match exactly):\n"
        "File: `widget.py` in the project root.\n"
        "- `create(name: str = 'x') -> Widget`"
    )
    request = ProjectRequest(
        description="Build a widget.\n\n" + contract
    )
    llm = FakeLLM([json.dumps(valid_payload())])

    result = AnalystAgent(llm).run(request)

    assert contract in result.assumptions
    assert result.assumptions[-1] == contract
    assert llm.calls == 1


def test_required_interface_is_not_duplicated():
    contract = (
        "Required interface (file and function names must match exactly):\n"
        "File: `widget.py` in the project root."
    )
    payload = valid_payload()
    payload["assumptions"].append(contract)
    request = ProjectRequest(description="Build a widget.\n\n" + contract)
    llm = FakeLLM([json.dumps(payload)])

    result = AnalystAgent(llm).run(request)

    assert result.assumptions.count(contract) == 1
    assert llm.calls == 1


def test_normal_request_assumptions_remain_unchanged():
    payload = valid_payload()
    request = ProjectRequest(description="Build a simple calculator module.")
    llm = FakeLLM([json.dumps(payload)])

    result = AnalystAgent(llm).run(request)

    assert result.assumptions == payload["assumptions"]
    assert llm.calls == 1
