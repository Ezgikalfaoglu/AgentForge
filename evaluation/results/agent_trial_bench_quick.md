# Developer and QA agents on the live benchmark `bench_quick` (RK-01, RK-04)

- Source: `evaluation/results/bench_quick.json` and its saved states, team runs only
- Model `openai/gpt-oss-120b`, mode quick, 3 runs per request, code commit `4f06104`
- Counted team runs: 30; runs where the Developer ran: 27 (3 stopped earlier, in the Analyst or Architect step)
- Command: `python -m backend.benchmark.agent_trial --from-benchmark bench_quick` (no model call)

## RK-01 Developer: the code imports without error (goal: at least 4 of 5)

- First code version (before any fix round): **18/27 (67%)**
- Last code version (after at most one fix round): **27/27 (100%)**
- First versions after the new safe repairs, replayed on the same answers: **26/27 (96%)**

## RK-04 QA: every acceptance criterion linked to at least one existing test (goal: all)

- **26/27 (96%)** of the runs where QA ran
- Test files that were not valid Python: R2-2; still not valid after the new repair: none

## Per run

| Run | First version imports | After repair | Last version imports | Criteria with a test | First run passed | Final passed | Reference tests |
|---|---|---|---|---|---|---|---|
| R1-1 (completed) | yes | yes | yes | 9/9 | 78% | 100% | 100% |
| R1-2 (completed) | yes | yes | yes | 10/10 | 100% | 100% | 100% |
| R1-3 (completed) | yes | yes | yes | 9/9 | 100% | 100% | 100% |
| R2-1 (failed) | – | – | – | 0/0 | – | – | – |
| R2-2 (completed) | yes | yes | yes | 0/9 | 0% | 0% | 100% |
| R2-3 (completed) | yes | yes | yes | 8/8 | 100% | 100% | 100% |
| R3-1 (completed) | yes | yes | yes | 11/11 | 100% | 100% | 100% |
| R3-2 (completed) | yes | yes | yes | 9/9 | 100% | 100% | 100% |
| R3-3 (completed) | no | yes | yes | 11/11 | 0% | 100% | 100% |
| R4-1 (completed) | no | no | yes | 8/8 | 0% | 100% | 100% |
| R4-2 (completed) | yes | yes | yes | 9/9 | 100% | 100% | 100% |
| R4-3 (completed) | yes | yes | yes | 10/10 | 100% | 100% | 100% |
| R5-1 (completed) | no | yes | yes | 10/10 | 0% | 100% | 100% |
| R5-2 (completed) | yes | yes | yes | 10/10 | 100% | 100% | 100% |
| R5-3 (completed) | no | yes | yes | 10/10 | 0% | 100% | 100% |
| R6-1 (completed) | no | yes | yes | 7/7 | 0% | 86% | 100% |
| R6-2 (completed) | no | yes | yes | 7/7 | 0% | 100% | 100% |
| R6-3 (completed) | yes | yes | yes | 9/9 | 100% | 100% | 100% |
| R7-1 (completed) | yes | yes | yes | 9/9 | 100% | 100% | 100% |
| R7-2 (completed) | no | yes | yes | 8/8 | 0% | 100% | 100% |
| R7-3 (failed) | – | – | – | 0/0 | – | – | – |
| R8-1 (completed) | yes | yes | yes | 10/10 | 100% | 100% | 100% |
| R8-2 (completed) | yes | yes | yes | 11/11 | 100% | 100% | 100% |
| R8-3 (completed) | yes | yes | yes | 11/11 | 100% | 100% | 100% |
| R9-1 (completed) | no | yes | yes | 8/8 | 0% | 88% | 100% |
| R9-2 (completed) | yes | yes | yes | 5/5 | 100% | 100% | 100% |
| R9-3 (failed) | – | – | – | 0/0 | – | – | – |
| R10-1 (completed) | no | yes | yes | 15/15 | 0% | 100% | 100% |
| R10-2 (completed) | yes | yes | yes | 18/18 | 94% | 100% | 100% |
| R10-3 (completed) | yes | yes | yes | 15/15 | 0% | 100% | 100% |

The benchmark numbers come from the agents at the commit above. The repairs and prompt rules added after it are measured here only by replaying them on the same saved answers; a new live run is needed to measure them end to end.
