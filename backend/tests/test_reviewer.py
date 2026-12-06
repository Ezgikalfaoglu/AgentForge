"""Reviewer agent unit tests.

Owner: Azra
Tasks: GA-06, GA-09
"""

import json

import pytest

from backend.agents.base import AgentOutputError
from backend.agents.reviewer import ReviewerAgent
from backend.core.llm import LLMResponse
from backend.schemas.models import CodeBundle, Requirements, Review
from backend.schemas.models import TestRun as RunResult


class FakeLLM:
    name = "fake-llm"

    def __init__(self, responses):
        self.responses = responses
        self.calls = 0
        self.last_payload = None

    def chat(self, agent, system, user):

        if self.calls >= len(self.responses):
            raise AssertionError("Unexpected additional LLM call.")

        self.last_payload = user

        response = self.responses[self.calls]
        self.calls += 1

        return LLMResponse(text=response)


@pytest.fixture
def requirements():

    return Requirements(
        summary="A simple calculator.",
        assumptions=["Each operation is independent."],
        stories=[
            {
                "id": "US-1",
                "story": "As a user, I want to add numbers.",
                "acceptance_criteria": [
                    {
                        "id": "US-1.1",
                        "text": "add(2, 3) returns 5.",
                    }
                ],
            }
        ],
    )


@pytest.fixture
def code():

    return CodeBundle(
        files=[
            {
                "path": "calculator.py",
                "content": ("def add(a, b):\n    return a + b\n"),
            }
        ]
    )


def valid_review(verdict="approve"):

    return {
        "verdict": verdict,
        "comments": [
            "The add function implements US-1.",
            "Consider validating numeric input types.",
        ],
        "security_notes": [],
    }


def make_run(
    passed=6,
    failed=0,
    errors=0,
    ok=True,
):

    return RunResult(
        id="R1",
        round=0,
        passed=passed,
        failed=failed,
        errors=errors,
        ok=ok,
        output="Test execution completed.",
    )


@pytest.mark.parametrize(
    "verdict",
    ["approve", "changes_requested"],
)
def test_successful_tests_preserve_verdict(requirements, code, verdict):

    llm = FakeLLM([json.dumps(valid_review(verdict))])

    agent = ReviewerAgent(llm)

    result = agent.review(
        requirements,
        code,
        make_run(),
    )

    assert isinstance(result, Review)
    assert result.verdict == verdict
    assert llm.calls == 1


@pytest.mark.parametrize(
    "last_run",
    [
        make_run(
            passed=4,
            failed=2,
            ok=False,
        ),
        make_run(
            passed=0,
            errors=1,
            ok=False,
        ),
        make_run(
            passed=6,
            ok=False,
        ),
        make_run(
            passed=0,
            ok=False,
        ),
        None,
        make_run(
            passed=4,
            failed=2,
            ok=True,
        ),
        make_run(
            passed=4,
            errors=1,
            ok=True,
        ),
        make_run(
            passed=0,
            ok=True,
        ),
    ],
)
def test_unsuccessful_runs_cannot_be_approved(requirements, code, last_run):

    llm = FakeLLM([json.dumps(valid_review("approve"))])

    agent = ReviewerAgent(llm)

    result = agent.review(
        requirements,
        code,
        last_run,
    )

    assert result.verdict == "changes_requested"
    assert 2 <= len(result.comments) <= 5
    assert "Approval blocked" in result.comments[0]
    assert llm.calls == 1


@pytest.mark.parametrize(
    "invalid_case",
    [
        "one_comment",
        "six_comments",
        "blank_comment",
        "blank_security_note",
        "invalid_verdict",
    ],
)
def test_invalid_review_retries_once(requirements, code, invalid_case):

    invalid = valid_review()

    if invalid_case == "one_comment":
        invalid["comments"] = ["Only one comment."]

    elif invalid_case == "six_comments":
        invalid["comments"] = [f"Comment {i}" for i in range(6)]

    elif invalid_case == "blank_comment":
        invalid["comments"] = [
            "Valid observation.",
            "   ",
        ]

    elif invalid_case == "blank_security_note":
        invalid["security_notes"] = ["   "]

    elif invalid_case == "invalid_verdict":
        invalid["verdict"] = "unknown"

    llm = FakeLLM(
        [
            json.dumps(invalid),
            json.dumps(valid_review()),
        ]
    )

    agent = ReviewerAgent(llm)

    result = agent.review(
        requirements,
        code,
        make_run(),
    )

    assert isinstance(result, Review)
    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_invalid_json_retries_once(requirements, code):

    llm = FakeLLM(
        [
            "Invalid JSON",
            json.dumps(valid_review()),
        ]
    )

    agent = ReviewerAgent(llm)

    result = agent.review(
        requirements,
        code,
        make_run(),
    )

    assert isinstance(result, Review)
    assert llm.calls == 2
    assert agent.last_attempts == 2


def test_invalid_output_after_retry_raises_error(requirements, code):

    llm = FakeLLM(
        [
            "Invalid JSON",
            "Still invalid JSON",
        ]
    )

    agent = ReviewerAgent(llm)

    with pytest.raises(AgentOutputError):
        agent.review(
            requirements,
            code,
            make_run(),
        )

    assert llm.calls == 2


def test_security_notes_are_preserved(requirements, code):

    payload = valid_review()

    payload["security_notes"] = ["Review numeric input validation."]

    llm = FakeLLM([json.dumps(payload)])

    agent = ReviewerAgent(llm)

    result = agent.review(
        requirements,
        code,
        make_run(
            passed=4,
            failed=2,
            ok=False,
        ),
    )

    assert result.verdict == "changes_requested"

    assert result.security_notes == (payload["security_notes"])


def test_real_test_results_are_sent_to_llm(requirements, code):

    llm = FakeLLM([json.dumps(valid_review())])

    agent = ReviewerAgent(llm)

    run = make_run(
        passed=4,
        failed=2,
        errors=1,
        ok=False,
    )

    agent.review(
        requirements,
        code,
        run,
    )

    payload = json.loads(llm.last_payload)
    received = payload["last_test_run"]

    assert received["id"] == run.id
    assert received["round"] == run.round
    assert received["passed"] == run.passed
    assert received["failed"] == run.failed
    assert received["errors"] == run.errors
    assert received["ok"] == run.ok


def test_reviewer_comments_remain_bounded(requirements, code):

    payload = valid_review("changes_requested")

    payload["comments"] = [f"Review observation {i}" for i in range(5)]

    llm = FakeLLM([json.dumps(payload)])

    agent = ReviewerAgent(llm)

    result = agent.review(
        requirements,
        code,
        make_run(
            passed=4,
            failed=2,
            ok=False,
        ),
    )

    assert result.verdict == "changes_requested"
    assert len(result.comments) == 5


def test_reviewer_prompt_contains_required_rules():

    agent = ReviewerAgent(FakeLLM([]))

    prompt = agent.system_prompt().lower()

    assert "changes_requested" in prompt
    assert "approve" in prompt
    assert "2 to 5" in prompt
    assert "security_notes" in prompt
    assert "json" in prompt
