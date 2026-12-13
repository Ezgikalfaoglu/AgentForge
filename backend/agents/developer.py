"""Developer agent: design -> source code. In the fix loop it also gets the failed test output.
Owner: Eda.

Output checks (RK-02), applied to every answer, first version and fix rounds alike:
- Test files are refused: anything under a tests/ folder, test_*.py, *_test.py and conftest.py.
  Tests belong to QA, so the Developer can never add, change or replace a test.
- Paths outside the design are refused: absolute paths, paths with "..", and files the Architect
  did not plan. Only the planned non-test files of the design are accepted.
- Planned non-test files that the answer does not contain are listed as missing.
Refused and missing files are kept in `last_check` and written into the bundle notes, which the
orchestrator sends in the code_generated event, so they are visible in the event stream.
The kept files also get the static safety check (RK-05, services/static_check.py): findings are
kept in `last_static_check` and added to the notes the same way, as input for the Reviewer.

Live tuning (RK-01), from the official benchmark: before the checks, the kept files get two safe
repairs (services/code_repair.py): relative imports between root files become absolute imports,
and text "\\n" written instead of real line breaks is turned back into line breaks, only when that
makes the file valid. If a file is still not valid Python, the model is asked once more with the
exact syntax errors. Repairs and the retry are written into the notes.
If no file is left after the checks, the step fails with a clear message instead of handing an
empty bundle to QA and the sandbox.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath

from ..schemas.models import CodeBundle, Design, Requirements, SourceFile, TestRun
from ..services.code_repair import broken_files, repair_files
from ..services.static_check import StaticCheckReport, check_files
from .base import AgentOutputError, BaseAgent, as_payload


def normalize_path(path: str) -> str:
    """Same spelling for the design and the answer: forward slashes, no leading "./"."""
    clean = path.strip().replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    return clean


def is_test_path(path: str) -> bool:
    parts = PurePosixPath(normalize_path(path)).parts
    if not parts:
        return False
    name = parts[-1]
    return (any(part in ("tests", "test") for part in parts[:-1])
            or (name.startswith("test_") and name.endswith(".py"))
            or name.endswith("_test.py")
            or name == "conftest.py")


def is_unsafe_path(path: str) -> bool:
    clean = normalize_path(path)
    return (not clean or clean.startswith("/") or ":" in clean.split("/")[0]
            or ".." in PurePosixPath(clean).parts)


def planned_code_files(design: Design) -> list[str]:
    """The files the Developer must write: every planned file that is not a test file."""
    seen: list[str] = []
    for plan in design.files:
        path = normalize_path(plan.path)
        if not is_test_path(path) and path not in seen:
            seen.append(path)
    return seen


@dataclass
class RejectedFile:
    path: str
    reason: str


@dataclass
class OutputCheck:
    accepted: list[str] = field(default_factory=list)
    rejected: list[RejectedFile] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.rejected and not self.missing

    def summary(self) -> str:
        """One readable line for the event stream. Empty when nothing was wrong."""
        parts = []
        if self.rejected:
            parts.append("Refused files: " + "; ".join(f"{r.path} ({r.reason})" for r in self.rejected) + ".")
        if self.missing:
            parts.append("Planned files missing: " + ", ".join(self.missing) + ".")
        return " ".join(parts)


def check_bundle(bundle: CodeBundle, design: Design) -> tuple[list[SourceFile], OutputCheck]:
    """Keeps only the planned non-test files of the design. Returns the kept files and the report."""
    planned = planned_code_files(design)
    check = OutputCheck()
    kept: list[SourceFile] = []
    for f in bundle.files:
        path = normalize_path(f.path)
        if is_unsafe_path(f.path):
            check.rejected.append(RejectedFile(f.path, "unsafe path"))
        elif is_test_path(path):
            check.rejected.append(RejectedFile(f.path, "test file, tests belong to QA"))
        elif path not in planned:
            check.rejected.append(RejectedFile(f.path, "not in the design"))
        elif path in check.accepted:
            check.rejected.append(RejectedFile(f.path, "duplicate, the first copy was kept"))
        else:
            check.accepted.append(path)
            kept.append(SourceFile(path=path, content=f.content))
    check.missing = [p for p in planned if p not in check.accepted]
    return kept, check


class DeveloperAgent(BaseAgent):
    name = "developer"
    prompt_file = "developer.md"
    output_model = CodeBundle

    def __init__(self, llm):
        super().__init__(llm)
        self.last_check: OutputCheck | None = None
        self.last_static_check: StaticCheckReport | None = None
        self.last_repairs_made: list[str] = []

    def run(self, requirements: Requirements, design: Design,
            previous: CodeBundle | None = None, failed_run: TestRun | None = None) -> CodeBundle:
        payload: dict = {"requirements": as_payload(requirements), "design": as_payload(design)}
        if previous is not None and failed_run is not None:
            payload["previous_code"] = as_payload(previous)
            payload["FAILED TESTS"] = {
                "round": failed_run.round,
                "failing": [r.model_dump() for r in failed_run.results if r.outcome in ("failed", "error")],
                "pytest_output": failed_run.output[-3000:],
                "instruction": "Fix the code so that these tests pass. Do not change the tests. Return all code files.",
            }
        self.last_check = None
        self.last_static_check = None
        self.last_repairs_made = []
        bundle: CodeBundle = self.call(payload)
        kept, check = check_bundle(bundle, design)
        kept, repairs = repair_files(kept, fix_imports=True)
        broken = broken_files(kept)
        if broken:  # one more try, with the exact problems
            repairs.append("asked the model again because of syntax errors in: " + ", ".join(broken))
            retry = dict(payload, **{"PREVIOUS ANSWER PROBLEMS": {
                "syntax_errors": broken,
                "instruction": "Return all files again as valid Python with real line breaks."}})
            bundle = self.call(retry)
            kept, check = check_bundle(bundle, design)
            kept, more = repair_files(kept, fix_imports=True)
            repairs += more
        self.last_repairs_made = repairs
        self.last_check = check
        if not kept:
            raise AgentOutputError(
                "developer: no usable code file in the answer. " + (check.summary() or "The answer had no files."))
        notes = bundle.notes
        if repairs:
            notes = (notes + "\n\n" if notes else "") + "Repairs: " + "; ".join(repairs) + "."
        if not check.ok:
            notes = (notes + "\n\n" if notes else "") + "Output check: " + check.summary()
        self.last_static_check = check_files(kept)
        if not self.last_static_check.ok:
            notes = (notes + "\n\n" if notes else "") + "Static safety check: " + self.last_static_check.summary()
        return CodeBundle(files=kept, notes=notes)
