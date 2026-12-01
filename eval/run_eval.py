"""Evaluation: run the team on the sample requests and write the metrics to a CSV file.

Usage (from the repo root, with the venv active):
    python eval/run_eval.py                    # all requests in examples/requests.txt
    python eval/run_eval.py --limit 5          # only the first 5
Metrics per request: success, pass rate on the first try, pass rate at the end, fix rounds, tokens, seconds.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from devteam.config import load_settings  # noqa: E402
from devteam.orchestrator import Orchestrator  # noqa: E402


def load_requests(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", default=str(ROOT / "examples" / "requests.txt"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--out", default=str(ROOT / "eval" / f"results_{datetime.now():%Y%m%d_%H%M}.csv"))
    args = parser.parse_args()

    requests = load_requests(Path(args.requests))
    if args.limit:
        requests = requests[: args.limit]
    settings = load_settings()
    print(f"LLM: {settings.provider} · {len(requests)} requests")

    rows = []
    for i, req in enumerate(requests, start=1):
        state = Orchestrator(settings).run(req)
        first, last = state.first_run, state.last_run
        row = {
            "request": req,
            "status": state.status,
            "first_try_pass_rate": round(first.pass_rate, 3) if first else 0,
            "final_pass_rate": round(last.pass_rate, 3) if last else 0,
            "tests": last.total if last else 0,
            "fix_rounds": state.fix_rounds,
            "tokens": state.tokens_used,
            "seconds": state.seconds,
            "stop_reason": state.stop_reason,
        }
        rows.append(row)
        print(f"{i:>2}. {state.status:8} first={row['first_try_pass_rate']:.0%} final={row['final_pass_rate']:.0%} "
              f"rounds={state.fix_rounds} · {req[:60]}")

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    n = len(rows)
    success = sum(r["status"] == "success" for r in rows)
    print("\nSummary")
    print(f"  Task success rate:        {success}/{n} = {success / n:.0%}")
    print(f"  Avg. pass rate first try: {sum(r['first_try_pass_rate'] for r in rows) / n:.0%}")
    print(f"  Avg. pass rate at end:    {sum(r['final_pass_rate'] for r in rows) / n:.0%}")
    print(f"  Avg. fix rounds:          {sum(r['fix_rounds'] for r in rows) / n:.2f}")
    print(f"  Results saved to {args.out}")


if __name__ == "__main__":
    main()
