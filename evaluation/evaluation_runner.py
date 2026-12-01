"""Command-line entry for the benchmark (owner: Berfin, metrics: Eda).

Usage (from repo root):  python -m evaluation.evaluation_runner --mode quick
Writes evaluation/results/<run_id>.json. Never edit result files by hand.
"""
import argparse

from backend.benchmark.runner import run_benchmark

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", default="quick", choices=["quick", "deep"])
    p.add_argument("--questions", nargs="*", default=None)
    a = p.parse_args()
    run_benchmark(run_id=f"bench_{a.mode}", question_ids=a.questions)
