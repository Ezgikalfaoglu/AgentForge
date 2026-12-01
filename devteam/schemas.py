"""JSON contracts between the agents. Every agent output is validated against one of these."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class UserStory(BaseModel):
    id: str
    story: str
    acceptance_criteria: list[str] = Field(min_length=1)


class Requirements(BaseModel):
    summary: str
    stories: list[UserStory] = Field(min_length=1)


class FilePlan(BaseModel):
    path: str
    purpose: str


class Design(BaseModel):
    components: list[str]
    files: list[FilePlan] = Field(min_length=1)
    interfaces: list[str]
    notes: str = ""


class SourceFile(BaseModel):
    path: str
    content: str


class CodeBundle(BaseModel):
    files: list[SourceFile] = Field(min_length=1)
    notes: str = ""


class TestBundle(BaseModel):
    files: list[SourceFile] = Field(min_length=1)
    notes: str = ""


class Review(BaseModel):
    verdict: Literal["approve", "changes_requested"]
    comments: list[str]


class TestRun(BaseModel):
    round: int
    passed: int
    failed: int
    errors: int
    ok: bool
    output: str

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.errors

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0
