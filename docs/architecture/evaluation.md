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

Baseline rule (decide in CA-09 and write it here): the single agent writes code and tests in one answer and
gets the same fix rounds, with the same failing-test feedback, as the team.

Human-judged: the code quality rubric, two raters, blind to the system. Store ratings in
`evaluation/results/ratings.csv`. Never fill a number by hand. Report only what the runs produced,
including results that do not favor AgentForge. Offline demo runs are never evaluation results.
