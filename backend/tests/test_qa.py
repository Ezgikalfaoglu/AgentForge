"""QA agent coverage check.

Owner: Eda
Task: RK-03 (a test name that does not exist in the test files never reaches the traceability map)
"""
import json

import pytest

from backend.agents.qa import QAAgent, bare_test_name, check_coverage, find_test_names
from backend.core.llm import LLMResponse
from backend.core.traceability import build_traceability
from backend.schemas import models
from backend.schemas.models import CodeBundle, Design, Requirements

TEST_FILE = '''
import pytest
from app import add_book, list_books


def test_add_book_returns_201():
    assert add_book("x") == 201


@pytest.mark.parametrize("isbn", ["1", "2"])
def test_find_by_isbn(isbn):
    assert isbn


async def test_async_listing():
    assert list_books() == []


class TestLibrary:
    def test_list_is_empty_at_start(self):
        assert list_books() == []

    def helper(self):
        return 1


def helper_not_a_test():
    pass
'''


class FakeLLM:
    """Returns prepared answers without calling a real LLM."""

    name = "fake-llm"

    def __init__(self, responses: list[str]):
        self.responses = responses
        self.calls = 0

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        if self.calls >= len(self.responses):
            raise AssertionError("Unexpected additional LLM call.")
        text = self.responses[self.calls]
        self.calls += 1
        return LLMResponse(text=text)


def answer(coverage: list[dict], content: str = TEST_FILE, path: str = "tests/test_app.py",
           notes: str = "tests written") -> str:
    return json.dumps({"files": [{"path": path, "content": content}], "coverage": coverage, "notes": notes})


@pytest.fixture
def requirements():
    return Requirements(
        summary="A simple book library API.",
        assumptions=["Books are stored in memory."],
        stories=[{
            "id": "US-1",
            "story": "As a user, I want to add and find books.",
            "acceptance_criteria": [
                {"id": "US-1.1", "text": "Adding a valid book returns 201."},
                {"id": "US-1.2", "text": "A book can be found by its ISBN."},
            ],
        }],
    )


@pytest.fixture
def design():
    return Design(components=["API"], interfaces=["add_book", "list_books"],
                  files=[{"path": "app.py", "purpose": "API", "stories": ["US-1"]}])


@pytest.fixture
def code():
    return CodeBundle(files=[{"path": "app.py", "content": "def add_book(x):\n    return 201\n"}])


def write_tests(requirements, design, code, text):
    agent = QAAgent(FakeLLM([text]))
    return agent, agent.write_tests(requirements, design, code)


# ---- finding real test names -----------------------------------------------------------------
def test_find_test_names_sees_functions_async_and_class_methods():
    assert find_test_names(TEST_FILE) == {
        "test_add_book_returns_201", "test_find_by_isbn", "test_async_listing", "test_list_is_empty_at_start",
    }


def test_find_test_names_ignores_helpers_and_non_test_classes():
    source = "class Helper:\n    def test_inside(self):\n        pass\n\ndef make():\n    pass\n"
    assert find_test_names(source) == set()


def test_find_test_names_does_not_run_the_file():
    """ast only reads the file: code at module level must not run."""
    assert find_test_names("raise SystemExit('ran')\n\ndef test_ok():\n    pass\n") == {"test_ok"}


@pytest.mark.parametrize("name, bare", [
    ("test_x", "test_x"),
    ("tests/test_app.py::test_x", "test_x"),
    ("tests/test_app.py::TestLibrary::test_x", "test_x"),
    ("test_x[case-1]", "test_x"),
    ("  test_x  ", "test_x"),
])
def test_bare_test_name(name, bare):
    assert bare_test_name(name) == bare


# ---- the coverage check ------------------------------------------------------------------------
def test_existing_tests_are_kept(requirements, design, code):
    agent, bundle = write_tests(requirements, design, code, answer([
        {"test": "test_add_book_returns_201", "criteria": ["US-1.1"]},
        {"test": "test_find_by_isbn", "criteria": ["US-1.2"]},
    ]))
    assert [(c.test, c.criteria) for c in bundle.coverage] == [
        ("test_add_book_returns_201", ["US-1.1"]), ("test_find_by_isbn", ["US-1.2"])]
    assert agent.last_coverage_check.warnings == []
    assert bundle.notes == "tests written"


def test_made_up_test_name_is_dropped_with_a_warning(requirements, design, code):
    agent, bundle = write_tests(requirements, design, code, answer([
        {"test": "test_add_book_returns_201", "criteria": ["US-1.1"]},
        {"test": "test_isbn_lookup_works", "criteria": ["US-1.2"]},
    ]))
    assert [c.test for c in bundle.coverage] == ["test_add_book_returns_201"]
    assert agent.last_coverage_check.dropped == ["test_isbn_lookup_works"]
    assert "test_isbn_lookup_works" in bundle.notes and "Coverage check" in bundle.notes


def test_pytest_style_names_are_normalized(requirements, design, code):
    agent, bundle = write_tests(requirements, design, code, answer([
        {"test": "tests/test_app.py::TestLibrary::test_list_is_empty_at_start", "criteria": ["US-1.1"]},
        {"test": "test_find_by_isbn[1]", "criteria": ["US-1.2"]},
    ]))
    assert [c.test for c in bundle.coverage] == ["test_list_is_empty_at_start", "test_find_by_isbn"]
    assert agent.last_coverage_check.dropped == []


def test_entries_for_the_same_test_are_merged():
    bundle = models.TestBundle(files=[{"path": "tests/test_app.py", "content": TEST_FILE}], coverage=[
        {"test": "test_add_book_returns_201", "criteria": ["US-1.1"]},
        {"test": "test_add_book_returns_201", "criteria": ["US-1.1", "US-1.2"]},
    ])
    kept, _ = check_coverage(bundle)
    assert [(c.test, c.criteria) for c in kept] == [("test_add_book_returns_201", ["US-1.1", "US-1.2"])]


def test_unparsable_test_file_gives_a_warning_and_no_coverage():
    bundle = models.TestBundle(files=[{"path": "tests/test_app.py", "content": "def test_x(:\n"}],
                        coverage=[{"test": "test_x", "criteria": ["US-1.1"]}])
    kept, check = check_coverage(bundle)
    assert kept == []
    assert check.unparsable_files == ["tests/test_app.py"]
    assert any("syntax error" in w for w in check.warnings)


def test_tests_from_several_files_are_found():
    bundle = models.TestBundle(files=[
        {"path": "tests/test_a.py", "content": "def test_a():\n    pass\n"},
        {"path": "tests/test_b.py", "content": "def test_b():\n    pass\n"},
    ], coverage=[{"test": "test_a", "criteria": ["US-1.1"]}, {"test": "test_b", "criteria": ["US-1.2"]}])
    kept, check = check_coverage(bundle)
    assert [c.test for c in kept] == ["test_a", "test_b"]
    assert check.found_tests == ["test_a", "test_b"]


# ---- acceptance criterion: a made-up name never reaches traceability ---------------------------
def test_made_up_test_name_does_not_reach_traceability(state, requirements, design, code):
    _, bundle = write_tests(requirements, design, code, answer([
        {"test": "test_add_book_returns_201", "criteria": ["US-1.1"]},
        {"test": "test_isbn_lookup_works", "criteria": ["US-1.2"]},
    ]))
    state.requirements, state.design, state.code, state.tests = requirements, design, code, bundle
    traces = {c.criterion_id: c for s in build_traceability(state) for c in s.criteria}
    assert traces["US-1.1"].tests == ["test_add_book_returns_201"]
    assert traces["US-1.2"].tests == []
    assert traces["US-1.2"].status == "untested"
    all_traced = [t for c in traces.values() for t in c.tests]
    assert "test_isbn_lookup_works" not in all_traced


def test_test_files_still_go_to_the_tests_folder(requirements, design, code):
    _, bundle = write_tests(requirements, design, code, answer(
        [{"test": "test_add_book_returns_201", "criteria": ["US-1.1"]}], path="app_checks.py"))
    assert [f.path for f in bundle.files] == ["tests/test_app_checks.py"]
