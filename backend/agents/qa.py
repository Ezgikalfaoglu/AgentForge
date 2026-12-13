"""QA agent: writes pytest tests and the coverage map (test -> acceptance criteria).  Owner: Eda.

Coverage check (RK-03): the model writes the coverage map itself, so it can name a test that is not
in the files it wrote. Every coverage entry is checked against the real test functions, found with
`ast` (the test files are parsed, never imported or run here):
- module level `def test_*` / `async def test_*`, and `test_*` methods of `Test*` classes.
- Names are compared the way pytest reports them in JUnit XML: "tests/test_app.py::test_x",
  "TestBooks::test_x" and "test_x[case]" all become "test_x".
An entry whose test does not exist is dropped and a warning is recorded, so a made-up test name can
never reach the traceability map: a criterion that only such a test claims becomes "untested".
A test file with a syntax error has no tests that can be found, so its entries are dropped too.
Warnings are kept in `last_coverage_check` and added to the bundle notes.

Live tuning (RK-04), from the official benchmark: one test file came back with the text "\\n" instead
of real line breaks, so pytest could not read it and the project could never pass (the Developer may
not touch tests). Test files now get the same safe repair as code (services/code_repair.py), and if a
test file is still not valid Python, the model is asked once more with the exact syntax errors.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field

from ..schemas.models import CodeBundle, Design, Requirements, TestBundle, TestCoverage
from ..services.code_repair import broken_files, repair_files
from .base import BaseAgent, as_payload


def bare_test_name(name: str) -> str:
    """The function name pytest reports: no file path, no class, no parameter id."""
    name = name.strip().split("::")[-1]
    return name.split("[", 1)[0].strip()


def find_test_names(source: str) -> set[str]:
    """Test functions pytest would collect from one file. Raises SyntaxError for broken files."""
    tree = ast.parse(source)
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            names.add(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                    names.add(item.name)
    return names


@dataclass
class CoverageCheck:
    found_tests: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    unparsable_files: list[str] = field(default_factory=list)

    @property
    def warnings(self) -> list[str]:
        out = [f"{path} could not be parsed (syntax error), so none of its tests can be traced."
               for path in self.unparsable_files]
        out += [f"Coverage names {name}, but no such test exists in the test files. The entry was dropped."
                for name in self.dropped]
        return out


def check_coverage(bundle: TestBundle) -> tuple[list[TestCoverage], CoverageCheck]:
    """Keeps only coverage entries whose test really exists. Entries for the same test are merged."""
    check = CoverageCheck()
    existing: set[str] = set()
    for f in bundle.files:
        try:
            existing |= find_test_names(f.content)
        except SyntaxError:
            check.unparsable_files.append(f.path)
    check.found_tests = sorted(existing)

    kept: dict[str, list[str]] = {}
    for cov in bundle.coverage:
        name = bare_test_name(cov.test)
        if name not in existing:
            if cov.test not in check.dropped:
                check.dropped.append(cov.test)
            continue
        criteria = kept.setdefault(name, [])
        criteria += [c for c in cov.criteria if c not in criteria]
    return [TestCoverage(test=name, criteria=crits) for name, crits in kept.items()], check


class QAAgent(BaseAgent):
    name = "qa"
    prompt_file = "qa_tests.md"
    output_model = TestBundle

    def __init__(self, llm):
        super().__init__(llm)
        self.last_coverage_check: CoverageCheck | None = None

    def write_tests(self, requirements: Requirements, design: Design, code: CodeBundle) -> TestBundle:
        self.last_coverage_check = None
        payload = {"requirements": as_payload(requirements), "design": as_payload(design), "code": as_payload(code)}
        tests: TestBundle = self.call(payload)
        tests.files, repairs = repair_files(tests.files, fix_imports=False)
        broken = broken_files(tests.files)
        if broken:  # one more try, with the exact problems
            repairs.append("asked the model again because of syntax errors in: " + ", ".join(broken))
            tests = self.call(dict(payload, **{"PREVIOUS ANSWER PROBLEMS": {
                "syntax_errors": broken,
                "instruction": "Return all test files again as valid Python with real line breaks."}}))
            tests.files, more = repair_files(tests.files, fix_imports=False)
            repairs += more
        # Tests may only live in tests/, so they can never overwrite application code.
        for f in tests.files:
            name = f.path.replace("\\", "/").split("/")[-1]
            f.path = f"tests/{name if name.startswith('test_') else 'test_' + name}"
        tests.coverage, check = check_coverage(tests)
        self.last_coverage_check = check
        if repairs:
            tests.notes = (tests.notes + "\n\n" if tests.notes else "") + "Repairs: " + "; ".join(repairs) + "."
        if check.warnings:
            tests.notes = (tests.notes + "\n\n" if tests.notes else "") + "Coverage check: " + " ".join(check.warnings)
        return tests
