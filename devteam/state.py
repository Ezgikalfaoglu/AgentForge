"""Shared project state. The Orchestrator owns it; every agent reads only the parts it needs."""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from .schemas import CodeBundle, Design, Requirements, Review, TestBundle, TestRun


class LogEntry(BaseModel):
    agent: str
    system_prompt: str
    user_message: str
    raw_response: str
    tokens: int
    valid: bool
    error: str = ""


class ProjectState(BaseModel):
    request: str
    started_at: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    llm: str = ""
    requirements: Requirements | None = None
    design: Design | None = None
    code: CodeBundle | None = None
    tests: TestBundle | None = None
    test_runs: list[TestRun] = Field(default_factory=list)
    review: Review | None = None
    fix_rounds: int = 0
    tokens_used: int = 0
    seconds: float = 0.0
    status: str = "running"  # running | success | failed | stopped
    stop_reason: str = ""
    log: list[LogEntry] = Field(default_factory=list)

    # ---------- helpers for the UI and the evaluation ----------
    @property
    def success(self) -> bool:
        return self.status == "success"

    @property
    def first_run(self) -> TestRun | None:
        return self.test_runs[0] if self.test_runs else None

    @property
    def last_run(self) -> TestRun | None:
        return self.test_runs[-1] if self.test_runs else None

    def all_files(self) -> dict[str, str]:
        files: dict[str, str] = {}
        for bundle in (self.code, self.tests):
            if bundle:
                files.update({f.path: f.content for f in bundle.files})
        return files

    def report_markdown(self) -> str:
        lines = ["# Run report", "", f"**Request:** {self.request}", "", f"**Status:** {self.status}"]
        if self.stop_reason:
            lines.append(f"**Stop reason:** {self.stop_reason}")
        lines += [f"**LLM:** {self.llm}  ·  **Tokens:** {self.tokens_used}  ·  **Fix rounds:** {self.fix_rounds}", ""]
        if self.requirements:
            lines += ["## User stories", ""]
            for s in self.requirements.stories:
                lines.append(f"- **{s.id}** {s.story}")
                lines += [f"  - {c}" for c in s.acceptance_criteria]
            lines.append("")
        if self.design:
            lines += ["## Design", ""] + [f"- `{f.path}`: {f.purpose}" for f in self.design.files] + [""]
        if self.test_runs:
            lines += ["## Test runs", "", "| Round | Passed | Failed | Errors |", "| --- | --- | --- | --- |"]
            lines += [f"| {r.round} | {r.passed} | {r.failed} | {r.errors} |" for r in self.test_runs]
            lines.append("")
        if self.review:
            lines += ["## Review", "", f"Verdict: **{self.review.verdict}**", ""] + [f"- {c}" for c in self.review.comments]
        return "\n".join(lines) + "\n"

    def to_zip(self) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for path, content in self.all_files().items():
                zf.writestr(f"generated/{path}", content)
            zf.writestr("REPORT.md", self.report_markdown())
            zf.writestr("state.json", self.model_dump_json(indent=2))
        return buf.getvalue()

    def save(self, runs_dir: str | Path = "runs") -> Path:
        folder = Path(runs_dir) / self.started_at.replace(":", "-")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "state.json").write_text(self.model_dump_json(indent=2), encoding="utf-8")
        (folder / "REPORT.md").write_text(self.report_markdown(), encoding="utf-8")
        return folder


def state_from_json(text: str) -> ProjectState:
    return ProjectState.model_validate(json.loads(text))
