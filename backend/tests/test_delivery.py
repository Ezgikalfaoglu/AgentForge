
"""Delivery report unit tests.

Owner: Azra
Tasks: GA-05, GA-09
"""

import pytest

from backend.core.state import ProjectState
from backend.schemas.models import (
    CodeBundle,
    Design,
    ProjectRequest,
    ProjectSession,
    Requirements,
    Review,
    StoryTrace,
)
from backend.schemas.models import (
    TestBundle as GeneratedTests,
)
from backend.schemas.models import (
    TestRun as RunResult,
)
from backend.services.delivery import to_markdown


@pytest.fixture
def delivery_state():

    return ProjectState(
        session=ProjectSession(
            id="pj_delivery_test",
            title="Calculator API",
            request=ProjectRequest(
                description=(
                    "Build a calculator REST API "
                    "with an addition endpoint."
                ),
                mode="quick",
            ),
            status="completed",
            run_label="offline_demo",
            tokens_used=1234,
        ),
        requirements=Requirements(
            summary="A calculator API.",
            assumptions=[
                "The application is stateless."
            ],
            stories=[
                {
                    "id": "US-1",
                    "story": (
                        "As a user, I want to add "
                        "two numbers."
                    ),
                    "acceptance_criteria": [
                        {
                            "id": "US-1.1",
                            "text": "Adding 2 and 3 returns 5.",
                        }
                    ],
                }
            ],
        ),
        design=Design(
            components=[
                "FastAPI application",
                "Calculator functions",
            ],
            files=[
                {
                    "path": "calculator.py",
                    "purpose": "Arithmetic operations",
                    "stories": ["US-1"],
                },
                {
                    "path": "calculator_api.py",
                    "purpose": "FastAPI endpoints",
                    "stories": ["US-1"],
                },
                {
                    "path": "tests/test_calculator.py",
                    "purpose": "Unit tests",
                    "stories": [],
                },
            ],
            interfaces=[
                "GET /add?a=2&b=3 -> 200"
            ],
            notes="No database is required.",
        ),
        code=CodeBundle(
            files=[
                {
                    "path": "calculator.py",
                    "content": (
                        "def add(a, b):\n"
                        "    return a + b\n"
                    ),
                },
                {
                    "path": "calculator_api.py",
                    "content": (
                        "from fastapi import FastAPI\n"
                        "app = FastAPI()\n"
                    ),
                },
            ]
        ),
        tests=GeneratedTests(
            files=[
                {
                    "path": "tests/test_calculator.py",
                    "content": (
                        "from calculator import add\n\n"
                        "def test_add():\n"
                        "    assert add(2, 3) == 5\n"
                    ),
                }
            ],
            coverage=[
                {
                    "test": "test_add",
                    "criteria": ["US-1.1"],
                }
            ],
        ),
        test_runs=[
            RunResult(
                id="R1",
                round=0,
                passed=1,
                failed=0,
                errors=0,
                ok=True,
            )
        ],
        traceability=[
            StoryTrace(
                story_id="US-1",
                story="Add two numbers.",
                status="passed",
                criteria=[
                    {
                        "criterion_id": "US-1.1",
                        "story_id": "US-1",
                        "text": "Adding 2 and 3 returns 5.",
                        "tests": ["test_add"],
                        "files": ["calculator.py"],
                        "status": "passed",
                    }
                ],
            )
        ],
        review=Review(
            verdict="approve",
            comments=[
                "The addition test passes.",
                "Input validation could be improved.",
            ],
            security_notes=[],
        ),
    )


def limitations(report):

    return report.split(
        "## Known Limitations", 1
    )[1].split("## Stopped", 1)[0]


def test_required_report_sections(delivery_state):

    report = to_markdown(delivery_state)

    sections = [
        "## Request",
        "## Requirements",
        "## Design",
        "## Test runs",
        "## Traceability",
        "## Review",
        "## How to Run",
        "## Known Limitations",
    ]

    for section in sections:
        assert section in report

    assert "# Calculator API" in report
    assert "US-1.1" in report
    assert "test_add" in report
    assert "Calculator functions" in report
    assert "No database is required." in report


def test_offline_demo_label(delivery_state):

    report = to_markdown(delivery_state)

    assert "Offline demo" in report
    assert "fixed data" in report
    assert "fixed agent responses" in limitations(report)


def test_live_run_label(delivery_state):

    delivery_state.session.run_label = "live"

    report = to_markdown(delivery_state)

    assert "Live run" in report
    assert "Offline demo" not in report


def test_token_count_comes_from_state(delivery_state):

    delivery_state.session.tokens_used = 9876

    report = to_markdown(delivery_state)

    assert "tokens used: 9876" in report
    assert "tokens used: 1234" not in report


def test_test_run_numbers_come_from_state(delivery_state):

    delivery_state.test_runs = [
        RunResult(
            id="R3",
            round=2,
            passed=12,
            failed=3,
            errors=1,
            ok=False,
        )
    ]

    report = to_markdown(delivery_state)

    assert "| R3 | 2 | 12 | 3 | 1 |" in report


def test_fastapi_run_instructions(delivery_state):

    report = to_markdown(delivery_state)

    assert (
        "python -m pip install "
        "pytest fastapi pydantic uvicorn httpx"
    ) in report

    assert (
        "python -m uvicorn calculator_api:app"
    ) in report

    assert "python -m pytest -q" in report


def test_cli_run_instructions(delivery_state):

    delivery_state.design = Design(
        components=["Python CLI"],
        files=[
            {
                "path": "cli.py",
                "purpose": "Command-line entry point",
                "stories": ["US-1"],
            }
        ],
        interfaces=["main()"],
    )

    delivery_state.code = CodeBundle(
        files=[
            {
                "path": "cli.py",
                "content": (
                    "def main():\n"
                    "    print('Calculator')\n\n"
                    "if __name__ == '__main__':\n"
                    "    main()\n"
                ),
            }
        ]
    )

    report = to_markdown(delivery_state)

    assert "python cli.py" in report
    assert "python -m pip install pytest" in report
    assert "python -m uvicorn" not in report


def test_library_without_entry_point(delivery_state):

    delivery_state.design = Design(
        components=["Python calculator library"],
        files=[
            {
                "path": "calculator.py",
                "purpose": "Arithmetic functions",
                "stories": ["US-1"],
            }
        ],
        interfaces=["add(a, b)"],
    )

    delivery_state.code = CodeBundle(
        files=[
            {
                "path": "calculator.py",
                "content": (
                    "def add(a, b):\n"
                    "    return a + b\n"
                ),
            }
        ]
    )

    report = to_markdown(delivery_state)

    assert (
        "No standalone executable entry point"
    ) in report

    assert "python -m uvicorn" not in report


def test_missing_application_code(delivery_state):

    delivery_state.code = None

    report = to_markdown(delivery_state)

    assert (
        "Application code has not been generated yet."
    ) in report

    assert (
        "Run instructions are not available."
    ) in report

    assert "python -m uvicorn" not in report


def test_missing_test_files(delivery_state):

    delivery_state.tests = None
    delivery_state.test_runs = []

    report = to_markdown(delivery_state)

    assert (
        "Test files have not been generated yet."
    ) in report

    assert (
        "No test run has been recorded."
    ) in limitations(report)

    assert "python -m pytest -q" not in report


def test_failed_tests_reported(delivery_state):

    delivery_state.test_runs = [
        RunResult(
            id="R1",
            round=0,
            passed=4,
            failed=2,
            errors=0,
            ok=False,
        )
    ]

    report = to_markdown(delivery_state)

    assert (
        "Latest test run R1 was not successful."
    ) in limitations(report)

    assert (
        "2 failed tests"
    ) in limitations(report)


def test_fixed_failures_are_not_current_limitations(
    delivery_state
):

    delivery_state.test_runs = [
        RunResult(
            id="R1",
            round=0,
            passed=4,
            failed=2,
            errors=0,
            ok=False,
        ),
        RunResult(
            id="R2",
            round=1,
            passed=6,
            failed=0,
            errors=0,
            ok=True,
        ),
    ]

    report = to_markdown(delivery_state)

    assert "| R1 | 0 | 4 | 2 | 0 |" in report
    assert "| R2 | 1 | 6 | 0 | 0 |" in report

    assert (
        "2 failed tests"
    ) not in limitations(report)

    assert (
        "Latest test run R1 was not successful."
    ) not in limitations(report)


def test_execution_errors_reported(delivery_state):

    delivery_state.test_runs = [
        RunResult(
            id="R1",
            round=0,
            passed=0,
            failed=0,
            errors=2,
            ok=False,
        )
    ]

    report = to_markdown(delivery_state)

    assert "2 errors" in limitations(report)


def test_changes_requested_reported(delivery_state):

    delivery_state.review = Review(
        verdict="changes_requested",
        comments=[
            "Fix the incorrect response.",
            "Add missing input validation.",
        ],
    )

    report = to_markdown(delivery_state)

    assert (
        "Verdict: **changes_requested**"
    ) in report

    assert (
        "The reviewer requested changes."
    ) in limitations(report)

    assert (
        "Fix the incorrect response."
    ) in limitations(report)


def test_security_notes_reported(delivery_state):

    delivery_state.review.security_notes = [
        "Avoid hardcoded credentials."
    ]

    report = to_markdown(delivery_state)

    assert (
        "Security: Avoid hardcoded credentials."
    ) in limitations(report)


def test_approved_review_keeps_observations(
    delivery_state
):

    report = to_markdown(delivery_state)

    assert "Verdict: **approve**" in report

    assert (
        "Input validation could be improved."
    ) in limitations(report)


def test_unverified_criteria_reported(delivery_state):

    delivery_state.traceability[0].criteria[0].status = (
        "untested"
    )

    report = to_markdown(delivery_state)

    assert (
        "Acceptance criteria without confirmed "
        "passing traceability: US-1.1."
    ) in limitations(report)


def test_stop_reason_reported(delivery_state):

    delivery_state.session.stop_reason = (
        "Maximum fix rounds reached."
    )

    report = to_markdown(delivery_state)

    assert "## Stopped" in report

    assert (
        "Stop reason: Maximum fix rounds reached."
    ) in limitations(report)


def test_session_error_reported(delivery_state):

    delivery_state.session.status = "failed"

    delivery_state.session.error = (
        "Agent output validation failed."
    )

    report = to_markdown(delivery_state)

    assert (
        "Session error: Agent output validation failed."
    ) in limitations(report)


def test_missing_reviewer_verdict(delivery_state):

    delivery_state.review = None

    report = to_markdown(delivery_state)

    assert (
        "No reviewer verdict has been recorded."
    ) in limitations(report)
def test_reviewer_observations_separated(delivery_state):
    report = to_markdown(delivery_state)

    section = report.split("## Known Limitations", 1)[1]

    assert "### Reviewer observations" in section

    known, observations = section.split(
        "### Reviewer observations", 1
    )

    assert "fixed agent responses" in known

    for comment in delivery_state.review.comments:
        assert comment not in known
        assert f"- {comment}" in observations
def test_successful_live_run_has_limitations_fallback(delivery_state):
    delivery_state.session.run_label = "live"
    delivery_state.session.error = None
    delivery_state.session.stop_reason = None

    report = to_markdown(delivery_state)

    known = limitations(report).split(
        "### Reviewer observations", 1
    )[0]

    assert (
        "No additional limitations were recorded "
        "in the current project state. "
        "This does not guarantee defect-free code."
    ) in known

    assert "fixed agent responses" not in known


def test_limitations_fallback_not_shown_when_limitations_exist(
    delivery_state
):
    delivery_state.session.run_label = "live"

    delivery_state.review.security_notes = [
        "Avoid hardcoded credentials."
    ]

    report = to_markdown(delivery_state)

    known = limitations(report).split(
        "### Reviewer observations", 1
    )[0]

    assert "Security: Avoid hardcoded credentials." in known
    assert "No additional limitations were recorded" not in known