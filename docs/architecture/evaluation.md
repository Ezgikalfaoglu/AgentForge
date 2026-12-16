# Evaluation method (Single agent vs AgentForge team)

Requests: `evaluation/requests.json` (10 small software requests). Each system runs every request 3 times
with the same model, the same token budget, the same sandbox and the same number of fix rounds.
Results go to `evaluation/results/<run_id>.json`.

| Metric | How | Owner |
|---|---|---|
| Final pass rate | passed / all of its own tests in the last run | Eda (implemented) |
| First-run pass rate | passed / all tests before any fix round | Eda (implemented) |
| Reference tests passed | hidden tests in `evaluation/reference_tests/` that neither system saw | Eda (implemented, RK-10) |
| Criteria coverage | acceptance criteria with at least one test / all criteria | Eda (implemented; baseline: human mapping, RK-09) |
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
| Requirements and coverage map | The baseline has no user stories and no test-to-criterion map. Its criteria metrics come only from a human mapping (see "Baseline criteria rule"); without one they are `null` |
| Review | The baseline has no Reviewer; review approved is a team-only metric |
| Prompt | One prompt for the baseline, one per role for the team. The coding and testing rules in the prompts are the same |

## Metric formulas (RK-09)

All formulas are in `backend/benchmark/metrics.py`. A metric is `null` when it cannot be measured for a
project; it is never estimated. Averages are taken only over rows with `counted: true` and a non-null value,
first per request (the mean of its runs) and then over the requests, so every request weighs the same;
the report always says how many requests and projects an average is based on.

| Metric | Formula | `null` when |
|---|---|---|
| `final_pass_rate` | passed / (passed + failed + errors) in the last test run | no test run |
| `first_run_pass_rate` | the same, for the first test run (round 0) | no test run |
| `criteria_coverage` | criteria with status other than `untested` / all criteria | no acceptance criteria (baseline without mapping) |
| `criteria_passed` | criteria with status `passed` / all criteria | no acceptance criteria (baseline without mapping) |
| `fix_rounds` | number of fix rounds used | never |
| `tokens_used` | input + output tokens over all model calls of the project | no tokens were counted |
| `execution_seconds` | last update − start of the project, in seconds | the project did not finish (cancelled, running) |
| `review_approved` | 1 if the Reviewer's verdict is `approve`, else 0 | no review (always for the baseline) |
| `reference_pass_rate` | passed / all hidden reference tests, run against the project's last code without its own tests | the request has no reference tests; a counted project without code scores 0 |
| `code_quality_rating` | mean of all rubric scores (raters × correctness, readability, safety) of the project | nobody rated it |

A test run in which nothing could run (collection error, import error, time limit) counts as 1 error, so its
pass rate is 0, not `null`: a project that crashes is not left out of the average.

Parametrized tests: `test_x[1]` and `test_x[2]` count as one test `test_x` for criteria, which passes only when
every case passed. The pass rates count every case, as pytest reports them.

### Baseline criteria rule

The single agent writes no acceptance criteria and does not say which test checks what, so `measure()` gives
`null` for its two criteria metrics. To compare criteria anyway, a person fills
`evaluation/results/baseline_coverage.csv` after the run, without changing any code or test:

```
run_id,request_id,run,criterion_id,tests
bench_quick,R4,1,R4.1,test_add_book;test_add_book_twice
bench_quick,R4,1,R4.2,
```

One row per acceptance criterion of the request (use the criteria of the hidden reference tests, RK-10, so
both systems are judged against the same list); `tests` lists the baseline tests that check it, separated by
`;`, and stays empty when no test does. `baseline_criteria()` then computes:

- coverage = criteria with at least one listed test that really exists in the baseline's test files / all rows
- criteria passed = criteria whose existing listed tests all passed in the last run / all rows

Names of tests that do not exist are ignored, the same rule as for the team's coverage map (RK-03). The
person mapping the tests does not see the team's map for the same request.

### Human ratings file

`evaluation/results/ratings.csv`, one row per rater and project:

```
run_id,request_id,system,run,rater,correctness,readability,safety
bench_quick,R4,multi_agent,1,azra,4,4,5
```

Scores are whole numbers from 1 to 5. A row with a wrong value stops the reader with its line number, so a
typo can never become a result. Raters see the code without the system name.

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

## Hidden reference tests and the summary table (RK-10)

`evaluation/reference_tests/<id>/` holds, for every request:

- `INTERFACE.md`: the file, function and endpoint names the code must use. The runner adds this text to the
  request for both systems alike, so the hidden tests can import the code. It only fixes names, inputs,
  outputs and error types; it does not show any test.
- `test_reference_<id>.py`: the hidden tests (8–22 per request, 122 in total). They check only what the request
  and the interface say. Neither system ever sees them.
- `solution/`: a short sample solution, used only by `backend/tests/test_reference.py` to prove that every
  reference test can be passed. It never reaches either system or the sandbox of a benchmark project.

After the benchmark, one command builds the tables:

```bash
python -m backend.benchmark.summary bench_quick
```

It runs the reference tests against the last code of every counted project (the project's own tests are left
out), keeps each reference run in `evaluation/results/<run_id>/reference/`, and writes
`evaluation/results/<run_id>_projects.csv` (one row per project, every metric) and
`evaluation/results/summary.csv` (metric × system: `n` requests, `projects`, `missing`, `mean`, `min`, `max`; every request weighs the same: the mean of the runs of each request first, then the mean and range of these request means). Running it again
gives the same table; `--rerun` runs the reference tests again. Offline demo results are refused.
