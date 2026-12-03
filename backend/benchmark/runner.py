"""Benchmark runner.  Owner: Berfin (execution), Eda (metrics).

Runs evaluation/requests.json through both systems with the same settings and writes
evaluation/results/<run_id>.json. Results are only ever produced by real live runs.

TODO(berfin, CA-10): run both systems per request (3 runs each), record model, budget and
settings, publish benchmark events, save BenchmarkResult rows with metrics.measure().
"""
from __future__ import annotations

import json
from pathlib import Path

REQUESTS = Path(__file__).resolve().parents[2] / "evaluation" / "requests.json"


def load_requests() -> list[dict]:
    return json.loads(REQUESTS.read_text(encoding="utf-8"))


def run_benchmark(run_id: str, request_ids: list[str] | None = None) -> None:
    raise NotImplementedError("Benchmark runner is not implemented yet (owner: Berfin, task CA-10)")
