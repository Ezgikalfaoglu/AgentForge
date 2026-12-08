# Evaluation method (Single agent vs AgentForge team)

Requests: `evaluation/requests.json` (10 small software requests). Each system runs every request 3 times
with the same model, the same token budget, the same sandbox and the same number of fix rounds.
Results go to `evaluation/results/<run_id>.json`.

| Metric | How | Owner |
|---|---|---|
| Final pass rate | passed / all of its own tests in the last run | Eda (implemented) |
| First-run pass rate | passed / all tests before any fix round | Eda (implemented) |
| Reference tests passed | hidden tests in `evaluation/reference_tests/` that neither system saw | Eda (RK-10) |
| Criteria coverage | acceptance criteria with at least one test / all criteria | Eda (implemented for the team; baseline rule: RK-09) |
| Criteria passed | criteria whose tests all passed / all criteria | Eda (implemented) |
| Fix rounds | rounds used before passing or stopping | Eda (implemented) |
| Review approved | 1 if the reviewer approved, else 0 (team only) | Eda (implemented) |
| Execution time | start → delivery, seconds | Eda (implemented) |
| Token consumption | sum over LLM calls | Berfin (accounting), Eda (metric) |
| Code quality rating | blind 1–5 rubric (correctness, readability, safety), two raters | Azra, Melike (raters) |

## Baseline rule (CA-09)

The single agent (`backend/benchmark/baseline.py`, prompt `backend/prompts/baseline.md`) writes the code and
the tests in one answer. Its tests then run in the same sandbox, and it goes through the same fix loop as the
team. The baseline class is a subclass of the team's orchestrator, so these parts are the same code, not a copy.

| Kept equal | How |
|---|---|
| Request | The same text from `evaluation/requests.json`, fenced as untrusted data |
| Model and call settings | Same `LLM_MODEL`, temperature, `LLM_MAX_OUTPUT_TOKENS`, `LLM_REASONING_EFFORT` |
| Token budget | Same budget for the whole project (`TOKEN_BUDGET_QUICK` / `TOKEN_BUDGET_DEEP`), same stop when it is used up |
| Sandbox | Same `run_tests`, same time limit, same environment, same collection rules |
| Fix rounds | Same limit (Quick 1, Deep 3) and the same early stop (`core/fix_loop.py`) |
| Feedback in a fix round | Same payload as the Developer gets: failing tests, last part of the pytest output, the previous code |
| Tests are frozen | After the first answer only code files may change; test files in a fix answer are ignored |
| Invalid answers | Same single retry when an answer is not valid JSON |

| Not equal | Why it matters when reading the results |
|---|---|
| Model calls | Baseline: 1 + fix rounds. Team: 5 + fix rounds. The baseline has more budget left per call |
| Who writes the tests | The baseline writes tests in the same answer as the code. The team's QA Engineer writes them after seeing the code and the acceptance criteria |
| Requirements and coverage map | The baseline has no user stories and no test-to-criterion map, so criteria coverage and criteria passed are not measured for it until RK-09 defines a rule |
| Review | The baseline has no Reviewer; review approved is a team-only metric |
| Prompt | One prompt for the baseline, one per role for the team. The coding and testing rules in the prompts are the same |

Because each system is judged by tests it wrote itself, "final pass rate" alone can favour whichever system
writes easier tests. The hidden reference tests (RK-10) are the comparison that does not depend on that.

Human-judged: the code quality rubric, two raters, blind to the system. Store ratings in
`evaluation/results/ratings.csv`. Never fill a number by hand. Report only what the runs produced,
including results that do not favor AgentForge. Offline demo runs are never evaluation results.

## How a benchmark is run (CA-10)

```bash
# backend/.env: AGENTFORGE_MODE=live, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL
python -m evaluation.evaluation_runner                              # 10 requests x 3 runs x 2 systems, quick
python -m evaluation.evaluation_runner --requests R1 R2 --runs 1    # a small check first
python -m evaluation.evaluation_runner --mode deep --run-id bench_deep
```

- Output: `evaluation/results/<run_id>.json` (fields: `docs/api-contracts/api.md`) and the full state of every
  project in `evaluation/results/<run_id>/states/`. Both are written by the runner; never edit them by hand.
- Order: request by request, run by run, the team and the baseline back to back. Each project gets a fresh
  token budget of the same size.
- A failed project is a row like any other. Rows with `counted: false` (model API unreachable, or cancelled)
  say nothing about either system: leave them out of every average. Two provider failures in a row stop the run.
- Stop with Ctrl+C and start the same command again to continue. Continuing with other settings (model, mode,
  budget, ...) is refused, so one file never mixes settings.
- Offline mode is refused: the offline answers are a fixed demo, not a measurement.
- When a request has `evaluation/reference_tests/<id>/INTERFACE.md` (RK-10), that text is added to the request
  for both systems alike.
