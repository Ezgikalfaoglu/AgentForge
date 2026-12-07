"""Developer agent output checks.

Owner: Eda
Task: RK-02 (the Developer can never touch tests, files outside the design are refused,
missing planned files are reported)
"""
import json

import pytest

from backend.agents.base import AgentOutputError
from backend.agents.developer import (DeveloperAgent, check_bundle, is_test_path, is_unsafe_path,
                                      planned_code_files)
from backend.core.llm import LLMResponse
from backend.schemas import models
from backend.schemas.models import CodeBundle, Design, Requirements


class FakeLLM:
    """Returns prepared answers without calling a real LLM."""

    name = "fake-llm"

    def __init__(self, responses: list[str]):
        self.responses = responses
        self.calls = 0
        self.users: list[str] = []

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        if self.calls >= len(self.responses):
            raise AssertionError("Unexpected additional LLM call.")
        self.users.append(user)
        text = self.responses[self.calls]
        self.calls += 1
        return LLMResponse(text=text)


def answer(*paths: str, notes: str = "built it") -> str:
    return json.dumps({"files": [{"path": p, "content": f"# {p}\n"} for p in paths], "notes": notes})


@pytest.fixture
def requirements():
    return Requirements(
        summary="A simple book library API.",
        assumptions=["Books are stored in memory."],
        stories=[{
            "id": "US-1",
            "story": "As a user, I want to add books.",
            "acceptance_criteria": [{"id": "US-1.1", "text": "Given a valid book, POST /books returns 201."}],
        }],
    )


@pytest.fixture
def design():
    return Design(
        components=["API", "Storage"],
        files=[
            {"path": "models.py", "purpose": "Book model", "stories": ["US-1"]},
            {"path": "storage.py", "purpose": "In-memory store", "stories": ["US-1"]},
            {"path": "app.py", "purpose": "FastAPI app", "stories": ["US-1"]},
            {"path": "tests/test_app.py", "purpose": "QA tests", "stories": ["US-1"]},
        ],
        interfaces=["POST /books"],
    )


def run(design, requirements, *responses, **kwargs):
    agent = DeveloperAgent(FakeLLM(list(responses)))
    return agent, agent.run(requirements, design, **kwargs)


# ---- path rules ------------------------------------------------------------------------------
@pytest.mark.parametrize("path", [
    "tests/test_app.py", "tests\\test_app.py", "./tests/helpers.py", "app/tests/x.py", "test/x.py",
    "test_app.py", "app_test.py", "conftest.py", "pkg/conftest.py",
])
def test_test_paths_are_detected(path):
    assert is_test_path(path)


@pytest.mark.parametrize("path", ["app.py", "storage.py", "testing_utils.py", "contest.py", "app/models.py"])
def test_code_paths_are_not_test_paths(path):
    assert not is_test_path(path)


@pytest.mark.parametrize("path", ["/etc/passwd", "../app.py", "app/../../x.py", "C:/x.py", "", "  "])
def test_unsafe_paths_are_detected(path):
    assert is_unsafe_path(path)


def test_planned_code_files_leave_out_tests(design):
    assert planned_code_files(design) == ["models.py", "storage.py", "app.py"]


# ---- agent behaviour ---------------------------------------------------------------------------
def test_clean_answer_is_kept_and_notes_unchanged(design, requirements):
    agent, bundle = run(design, requirements, answer("models.py", "storage.py", "app.py"))
    assert [f.path for f in bundle.files] == ["models.py", "storage.py", "app.py"]
    assert bundle.notes == "built it"
    assert agent.last_check.ok


def test_test_files_are_refused(design, requirements):
    agent, bundle = run(design, requirements,
                        answer("models.py", "storage.py", "app.py", "tests/test_app.py", "conftest.py"))
    assert all(not is_test_path(f.path) for f in bundle.files)
    refused = {r.path: r.reason for r in agent.last_check.rejected}
    assert "tests/test_app.py" in refused and "QA" in refused["tests/test_app.py"]
    assert "conftest.py" in refused
    assert "Refused files" in bundle.notes


def test_planned_test_file_is_still_refused(design, requirements):
    """The design lists tests/test_app.py, but that file is QA's, never the Developer's."""
    agent, bundle = run(design, requirements, answer("models.py", "storage.py", "app.py", "tests/test_app.py"))
    assert "tests/test_app.py" not in [f.path for f in bundle.files]


def test_files_outside_the_design_are_refused(design, requirements):
    agent, bundle = run(design, requirements,
                        answer("models.py", "storage.py", "app.py", "helpers.py", "../evil.py", "/tmp/x.py"))
    assert [f.path for f in bundle.files] == ["models.py", "storage.py", "app.py"]
    reasons = {r.path: r.reason for r in agent.last_check.rejected}
    assert reasons["helpers.py"] == "not in the design"
    assert reasons["../evil.py"] == "unsafe path"
    assert reasons["/tmp/x.py"] == "unsafe path"


def test_missing_planned_files_are_reported(design, requirements):
    agent, bundle = run(design, requirements, answer("models.py", "app.py"))
    assert agent.last_check.missing == ["storage.py"]
    assert "Planned files missing: storage.py" in bundle.notes


def test_paths_are_normalized_to_the_design_spelling(design, requirements):
    agent, bundle = run(design, requirements, answer("./models.py", ".\\storage.py", "app.py"))
    assert [f.path for f in bundle.files] == ["models.py", "storage.py", "app.py"]
    assert agent.last_check.ok


def test_duplicate_file_keeps_the_first_copy(design, requirements):
    text = json.dumps({"files": [
        {"path": "models.py", "content": "first"}, {"path": "models.py", "content": "second"},
        {"path": "storage.py", "content": "s"}, {"path": "app.py", "content": "a"},
    ], "notes": ""})
    agent, bundle = run(design, requirements, text)
    assert [f.content for f in bundle.files if f.path == "models.py"] == ["first"]
    assert agent.last_check.rejected[0].reason.startswith("duplicate")


def test_answer_with_only_tests_fails_clearly(design, requirements):
    with pytest.raises(AgentOutputError, match="no usable code file"):
        run(design, requirements, answer("tests/test_app.py", "conftest.py"))


def test_fix_round_cannot_change_tests(design, requirements):
    """In a fix round the Developer sees failing tests. Returning an edited test file must not work."""
    previous = CodeBundle(files=[{"path": "app.py", "content": "x"}])
    failed = models.TestRun(id="R1", round=0, ok=False, passed=0, failed=1, errors=0,
                            results=[models.TestResult(name="test_add_book", outcome="failed")],
                            output="AssertionError")
    agent, bundle = run(design, requirements,
                        answer("models.py", "storage.py", "app.py", "tests/test_app.py", notes="fixed"),
                        previous=previous, failed_run=failed)
    assert "FAILED TESTS" in agent.llm.users[0]
    assert "tests/test_app.py" not in [f.path for f in bundle.files]
    assert bundle.notes.startswith("fixed")


def test_check_bundle_does_not_change_the_input(design):
    original = CodeBundle(files=[{"path": "./app.py", "content": "a"}, {"path": "tests/t.py", "content": "t"}])
    kept, check = check_bundle(original, design)
    assert [f.path for f in original.files] == ["./app.py", "tests/t.py"]
    assert [f.path for f in kept] == ["app.py"]
    assert check.missing == ["models.py", "storage.py"]
