"""Benchmark summary (RK-10).  Owner: Eda.

Builds the result tables from the raw benchmark output, with one command:

    python -m backend.benchmark.summary bench_quick

Reads (all written by the runner or by people, never by this script):
  evaluation/results/<run_id>.json                one row per project (runner, CA-10)
  evaluation/results/<run_id>/states/*.json       the full state of every project (runner)
  evaluation/reference_tests/<request id>/        hidden reference tests (RK-10)
  evaluation/results/baseline_coverage.csv        optional human mapping for the baseline (RK-09)
  evaluation/results/ratings.csv                  optional human ratings (RK-09)

Writes:
  evaluation/results/<run_id>/reference/<session id>.json   the reference test run of each project
  evaluation/results/<run_id>_projects.csv                  one row per project, every metric
  evaluation/results/summary.csv                            metric x system: n, projects, missing, mean, min, max

Rules:
- Only rows with counted = true are used (cancelled runs and provider errors say nothing about a system).
- Every request weighs the same: a metric is first averaged over the counted runs of each request, then
  the mean, min and max are taken over these request means (the method of the report's results table).
  So a request with a failed run does not weigh less than one with three completed runs.
- A metric that is None for a project is left out of its request mean; `n` says how many requests each
  average is based on, `projects` how many counted projects had a value, and `missing` how many counted
  projects had no value.
- A counted project that delivered no code scores 0 on the reference tests: failing to deliver is a result.
- Reference test runs are kept, so running the command again gives the same table without running the
  tests again. --rerun runs them again.
- Offline demo results are refused, the same as in the runner.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from ..core.state import ProjectState
from ..schemas.models import TestRun
from . import metrics
from .runner import RESULTS_DIR, load_results, result_path, states_dir

SYSTEMS = ("multi_agent", "single_agent")
EXTRA = ("reference_pass_rate", "reference_passed", "reference_total", "code_quality_rating")


class SummaryError(RuntimeError):
    """The summary cannot be built. The message is written for the user."""


def _reference_run(state: ProjectState, request_id: str, cache: Path, rerun: bool,
                   reference_dir: Path | None) -> TestRun | None:
    if cache.is_file() and not rerun:
        return TestRun.model_validate_json(cache.read_text(encoding="utf-8"))
    run = metrics.run_reference_tests(state, request_id, reference_dir)
    if run is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(run.model_dump_json(), encoding="utf-8")
    return run


def project_rows(run_id: str, results_dir: Path | None = None, reference_dir: Path | None = None,
                 rerun: bool = False) -> list[dict]:
    data = load_results(run_id, results_dir)
    if data is None:
        raise SummaryError(f"No result file {result_path(run_id, results_dir)}. Run the benchmark first.")
    if not data.get("settings", {}).get("live", True):
        raise SummaryError("This result file comes from offline demo answers: it is not a measurement.")
    folder = states_dir(run_id, results_dir)
    base = results_dir or RESULTS_DIR
    mapping = metrics.load_baseline_coverage(base / "baseline_coverage.csv")
    ratings = metrics.load_ratings(base / "ratings.csv")

    rows = []
    for r in data["results"]:
        row = {"run_id": run_id, "request_id": r["request_id"], "system": r["system"], "run": r["run"],
               "counted": r["counted"], "status": r["status"], **r["metrics"]}
        row.update({k: None for k in EXTRA})
        state_file = folder / f"{r['session_id']}.json"
        if r["counted"] and state_file.is_file():
            state = ProjectState.from_json(state_file.read_text(encoding="utf-8"))
            has_reference = bool(metrics.reference_tests(r["request_id"], reference_dir))
            if has_reference and not state.code:
                row.update(reference_pass_rate=0.0, reference_passed=0, reference_total=0)
            elif has_reference:
                ref = _reference_run(state, r["request_id"], folder.parent / "reference" / f"{r['session_id']}.json",
                                     rerun, reference_dir)
                row.update(reference_pass_rate=metrics.reference_pass_rate(ref),
                           reference_passed=ref.passed if ref else None, reference_total=ref.total if ref else None)
            if r["system"] == "single_agent":
                row.update(metrics.baseline_criteria(state, mapping.get((run_id, r["request_id"], r["run"]))))
        row["code_quality_rating"] = metrics.code_quality_rating(ratings, run_id, r["request_id"], r["system"], r["run"])
        rows.append(row)
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    """metric x system over the counted rows: n (requests with a value), projects (counted projects with a
    value), missing, and mean, min, max of the request means (rounded to 4 decimals)."""
    names = list(metrics.ALL) + ["reference_pass_rate", "code_quality_rating"]
    out = []
    for name in names:
        for system in SYSTEMS:
            counted = [r for r in rows if r["system"] == system and r["counted"]]
            per_request: dict[str, list[float]] = {}
            for r in counted:
                if r.get(name) is not None:
                    per_request.setdefault(r["request_id"], []).append(float(r[name]))
            means = [sum(v) / len(v) for v in per_request.values()]
            projects = sum(len(v) for v in per_request.values())
            out.append({
                "metric": name, "system": system, "n": len(means), "projects": projects,
                "missing": len(counted) - projects,
                "mean": round(sum(means) / len(means), 4) if means else None,
                "min": round(min(means), 4) if means else None,
                "max": round(max(means), 4) if means else None,
            })
    return out


def _write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "" if row.get(k) is None else row[k] for k in columns})


def build(run_id: str, results_dir: Path | None = None, reference_dir: Path | None = None,
          rerun: bool = False) -> tuple[Path, Path]:
    base = results_dir or RESULTS_DIR
    rows = project_rows(run_id, results_dir, reference_dir, rerun)
    if not any(r["counted"] for r in rows):
        raise SummaryError("The result file has no counted project yet.")
    projects = base / f"{run_id}_projects.csv"
    summary = base / "summary.csv"
    head = ["run_id", "request_id", "system", "run", "counted", "status"]
    _write_csv(projects, rows, head + list(metrics.ALL) + list(EXTRA))
    table = [{"run_id": run_id, **r} for r in summarize(rows)]
    _write_csv(summary, table, ["run_id", "metric", "system", "n", "projects", "missing", "mean", "min", "max"])
    return projects, summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build summary.csv from a benchmark result file.")
    p.add_argument("run_id", help="for example bench_quick")
    p.add_argument("--rerun", action="store_true", help="run the reference tests again instead of using kept runs")
    a = p.parse_args(argv)
    try:
        projects, summary = build(a.run_id, rerun=a.rerun)
    except (SummaryError, ValueError) as exc:
        print(f"Summary not built: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {projects}\nWrote {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
