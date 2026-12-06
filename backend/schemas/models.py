"""Shared data contracts (v1).

Every record has a stable id. The graph, the traceability map, the delivery report and the UI are
all derived from these records, so change them only through the contract change procedure in
CONTRIBUTING.md.
Id prefixes: US user story, US-n.m acceptance criterion, F planned file, T test, R test run,
X agent execution.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

BuildMode = Literal["quick", "deep"]
RunLabel = Literal["live", "offline_demo"]
SessionStatus = Literal["queued", "running", "completed", "failed", "cancelled"]
TraceStatus = Literal["passed", "failing", "untested", "not_run"]
AgentName = Literal["orchestrator", "analyst", "architect", "developer", "qa", "reviewer", "baseline"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---- input --------------------------------------------------------------------------------------
class ProjectRequest(BaseModel):
    description: str = Field(min_length=15, max_length=1500,
                             description="Plain-language feature request. Untrusted user text.")
    mode: BuildMode = "quick"
    language: Literal["python"] = "python"


# ---- Requirements Analyst --------------------------------------------------------------------------
class AcceptanceCriterion(BaseModel):
    id: str = Field(description="Story id + number, for example US-1.2")
    text: str


class UserStory(BaseModel):
    id: str
    story: str
    acceptance_criteria: list[AcceptanceCriterion] = Field(min_length=1)


class Requirements(BaseModel):
    summary: str
    assumptions: list[str] = Field(default_factory=list)
    stories: list[UserStory] = Field(min_length=1)

    def criterion_ids(self) -> list[str]:
        return [c.id for s in self.stories for c in s.acceptance_criteria]


# ---- Architect ----------------------------------------------------------------------------------
class FilePlan(BaseModel):
    path: str
    purpose: str
    stories: list[str] = Field(default_factory=list, description="User story ids this file implements")


class Design(BaseModel):
    components: list[str]
    files: list[FilePlan] = Field(min_length=1)
    interfaces: list[str]
    notes: str = ""


# ---- Developer / QA -----------------------------------------------------------------------------
class SourceFile(BaseModel):
    path: str
    content: str


class CodeBundle(BaseModel):
    files: list[SourceFile] = Field(min_length=1)
    notes: str = ""


class TestCoverage(BaseModel):
    test: str = Field(description="pytest function name, for example test_delete_unknown_id_returns_404")
    criteria: list[str] = Field(min_length=1, description="Acceptance criterion ids this test checks")


class TestBundle(BaseModel):
    files: list[SourceFile] = Field(min_length=1)
    coverage: list[TestCoverage] = Field(default_factory=list)
    notes: str = ""


class TestResult(BaseModel):
    name: str
    outcome: Literal["passed", "failed", "error", "skipped"]
    message: str | None = None


class TestRun(BaseModel):
    id: str
    round: int = Field(description="0 = first run, n = after fix round n")
    passed: int
    failed: int
    errors: int
    ok: bool
    results: list[TestResult] = Field(default_factory=list)
    output: str = Field(default="", description="Last part of the pytest output")
    python_version: str | None = Field(default=None, description="Python that ran the tests, e.g. 3.12.4")
    pytest_version: str | None = Field(default=None, description="pytest that ran the tests")

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.errors

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0


class Review(BaseModel):
    verdict: Literal["approve", "changes_requested"]
    comments: list[str] = Field(min_length=1)
    security_notes: list[str] = Field(default_factory=list)


# ---- traceability ---------------------------------------------------------------------------------
class CriterionTrace(BaseModel):
    criterion_id: str
    story_id: str
    text: str
    tests: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    status: TraceStatus = "not_run"


class StoryTrace(BaseModel):
    story_id: str
    story: str
    status: TraceStatus = "not_run"
    criteria: list[CriterionTrace]


# ---- execution record --------------------------------------------------------------------------
class AgentExecution(BaseModel):
    id: str
    agent: AgentName
    task: str
    status: Literal["running", "done", "failed"] = "running"
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    attempts: int = 1
    note: str | None = None
    error: str | None = None
    input: dict | None = Field(default=None, description="What the step received: shortened, secrets masked")
    output: dict | None = Field(default=None, description="What the step returned: shortened, secrets masked")


# ---- graph (Build Canopy) ------------------------------------------------------------------------
class GraphNode(BaseModel):
    id: str
    kind: Literal["request", "agent", "story", "file", "test", "run", "review"]
    label: str
    status: str | None = None
    data: dict = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    kind: Literal["generates", "implements", "verifies", "runs", "fixes", "reviews", "pending"]


class ProjectGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


# ---- session ------------------------------------------------------------------------------------
class ProjectSession(BaseModel):
    id: str
    title: str
    request: ProjectRequest
    status: SessionStatus = "queued"
    run_label: RunLabel = "offline_demo"
    favorite: bool = False
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    tokens_used: int = 0
    error: str | None = None
    stop_reason: str | None = None


# ---- benchmark ----------------------------------------------------------------------------------
class BenchmarkRun(BaseModel):
    id: str
    request_ids: list[str]
    mode: BuildMode = "quick"
    status: SessionStatus = "queued"
    created_at: datetime = Field(default_factory=utcnow)


class BenchmarkResult(BaseModel):
    run_id: str
    request_id: str
    system: Literal["single_agent", "multi_agent"]
    metrics: dict[str, float | None] = Field(default_factory=dict,
                                             description="Only measured values. None = not measured.")
