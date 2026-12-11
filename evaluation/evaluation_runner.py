"""Command-line entry for the benchmark (owner: Berfin, metrics: Eda).

Usage (from the repo root, with AGENTFORGE_MODE=live in backend/.env):

    python -m evaluation.evaluation_runner                         # all requests, both systems, 3 runs, quick
    python -m evaluation.evaluation_runner --requests R1 R2 --runs 1
    python -m evaluation.evaluation_runner --mode deep --run-id bench_deep_final

Writes evaluation/results/<run_id>.json and the full project states in evaluation/results/<run_id>/states/.
Stop it with Ctrl+C at any time and start the same command again: it continues where it stopped.
Never edit result files by hand.
"""
import argparse
import sys

from backend.benchmark.runner import RUNS_PER_REQUEST, SYSTEMS, BenchmarkError, result_path, run_benchmark


def show(row: dict, done: int, total: int) -> None:
    m = row["metrics"]
    rate = "-" if m.get("final_pass_rate") is None else f"{m['final_pass_rate']:.0%}"
    note = "" if row["counted"] else "  (not counted, will be run again)"
    print(f"[{done}/{total}] {row['request_id']} {row['system']:<12} run {row['run']}: {row['status']:<14} "
          f"tests {rate:>4}  fix rounds {m.get('fix_rounds', 0):.0f}  {row['tokens']:>6} tokens  "
          f"{row['seconds']:>6.1f}s{note}", flush=True)
    if row["error"]:
        print(f"        {row['error'][:200]}", flush=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run the AgentForge benchmark: team vs single-agent baseline.")
    p.add_argument("--mode", default="quick", choices=["quick", "deep"])
    p.add_argument("--requests", nargs="*", default=None, help="request ids, default: all")
    p.add_argument("--runs", type=int, default=RUNS_PER_REQUEST, help="runs per request and system")
    p.add_argument("--systems", nargs="*", default=None, choices=list(SYSTEMS))
    p.add_argument("--run-id", default=None, help="name of the result file, default: bench_<mode>")
    a = p.parse_args(argv)
    run_id = a.run_id or f"bench_{a.mode}"
    try:
        data = run_benchmark(run_id, a.requests, a.mode, runs=a.runs, systems=a.systems, on_progress=show)
    except BenchmarkError as exc:
        print(f"Benchmark not started: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print(f"\nStopped. Results so far are in {result_path(run_id)}; run the same command to continue.")
        return 130
    print(f"\n{data['run']['status']}: {len(data['results'])} of {data['planned']} projects in {result_path(run_id)}")
    for system, c in data["counts"].items():
        print(f"  {system:<12} completed {c['completed']}, failed {c['failed']}, not counted {c['not_counted']}")
    if data["stopped_because"]:
        print(f"  {data['stopped_because']}")
    return 0 if data["run"]["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
