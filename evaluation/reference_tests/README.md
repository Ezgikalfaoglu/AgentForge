# Hidden reference tests (owner: Eda, task RK-10)

One folder per request in `evaluation/requests.json` (R1 … R10). The team writes these tests by hand,
from the request text only, before the benchmark runs. Neither the multi-agent team nor the single-agent
baseline ever sees them. After each run the benchmark copies them next to the generated code and runs
them with pytest, so both systems are judged by the same tests they did not write.

The interface each request must expose (file and function or endpoint names) is fixed in the request
folder's `INTERFACE.md`, and the same text is added to the request given to both systems.

## What is in each folder

| File | Who sees it |
|---|---|
| `INTERFACE.md` | Both systems: the runner adds it to the request text |
| `test_reference_<id>.py` | Nobody during a run. Only `python -m backend.benchmark.summary` runs it, after the benchmark |
| `solution/` | Nobody. `backend/tests/test_reference.py` uses it to prove every reference test can be passed |

Change these files only before a benchmark run. A run that started with other interfaces or tests cannot be
compared with one that started after the change.
