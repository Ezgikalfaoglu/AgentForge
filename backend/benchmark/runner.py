"""Benchmark runner.  Owner: Berfin (execution), Eda (metrics).

Runs evaluation/questions.json through both systems with the same settings and writes
evaluation/results/<run_id>.json. Results are only ever produced by real runs.

TODO(berfin, CA-10): run both systems per question (3 runs each), record budgets and settings,
publish benchmark events, save BenchmarkResult rows.
"""
from __future__ import annotations

import json
from pathlib import Path

QUESTIONS = Path(__file__).resolve().parents[2] / "evaluation" / "questions.json"


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def run_benchmark(run_id: str, question_ids: list[str] | None = None) -> None:
    raise NotImplementedError("Benchmark runner is not implemented yet (owner: Berfin, task CA-10)")
