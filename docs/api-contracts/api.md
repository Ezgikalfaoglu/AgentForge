# API contract (v1)

Base URL `http://localhost:8000/api`. The Vite dev server proxies `/api`, so the browser never needs keys.
Models: `backend/schemas/models.py` (Python) = `frontend/src/types/project.ts` (TypeScript).

| Method | Route | Returns | Status |
|---|---|---|---|
| GET | `/health` | `{status, mode, llm_configured}`; in offline mode also `offline_requests`, the only requests the offline demo can answer (QA-01) | ready |
| POST | `/projects` | body `ProjectRequest` → `202 {id, run_label}`; `422` in offline mode when no fixture answers the request (the message lists the supported requests, nothing is saved) | ready |
| GET | `/projects/history?q=&status=&favorite=` | project rows | ready (search: AF-02) |
| GET | `/projects/{id}` | `{session, requirements, design, executions, fix_rounds, token_budget, counts, app_ui}`. `app_ui` = `{available, files, notes, reason}` (App interface, below). `token_budget` is the token limit for the project's mode (Quick or Deep, from `.env`) | ready |
| GET | `/projects/{id}/events` | Server-Sent Events, replays past events first | ready |
| GET | `/projects/{id}/graph?mode=build\|agents\|story&story=` | `ProjectGraph` built from the state. `build` (default): the build tree; `agents`: every agent call in order (agent flow, FS-04); `story`: one story's chain, needs `story=<id>`. Every node has `data.layer`. `422` unknown mode or story (RK-08) | ready |
| GET | `/projects/{id}/code?version=` | `{versions, code, tests}`; `409` until code exists; `404` for a version that does not exist | ready |
| GET | `/projects/{id}/tests` | `{runs, fix_rounds, stop_reason}` | ready |
| GET | `/projects/{id}/traceability` | `StoryTrace[]` | ready |
| GET | `/projects/{id}/traceability/warnings` | `[{kind, message, test?, criterion_id?, file?}]`: where the QA agent's coverage map and test files disagree (`unknown_criterion`, `test_not_in_coverage`, `unparsable_test_file`, RK-06); `[]` when none | ready |
| GET | `/projects/{id}/review` | `Review`, `409` until ready | ready |
| POST | `/projects/{id}/cancel` | `202 {id, status: "cancelling"}`; `409` when the project already ended (CA-03, below) | ready |
| PATCH | `/projects/{id}` | body `{title?, favorite?}` → `{ok: true}`; `422` empty title or non-boolean favorite; `404` unknown project (AF-03) | ready |
| DELETE | `/projects/{id}` | `{ok, undo_token, undo_expires_at}` (Unix seconds); 404 if missing | ready |
| POST | `/projects/{id}/undo-delete` | `{undo_token}` → `{ok, id}` within 5 seconds; 404 for unknown token, 410 after expiry | ready |
| GET | `/projects/{id}/export?format=json\|markdown\|package` | file text; package is a ZIP download (with `static/index.html` and `run_app.py` when the project has an app interface); `422` for any other format | Melike |
| GET | `/projects/{id}/app` | `{status: "stopped"}` or `{status: "running", url, api_docs, port, started_at, stops_at}`, plus `app_ui` | ready |
| POST | `/projects/{id}/app` | starts the generated API with its page → the running info above; `409` when the project is not completed, has no page, or its code fails the static safety check | ready |
| DELETE | `/projects/{id}/app` | `{stopped}` | ready |
| GET | `/benchmark/requests` | evaluation requests | ready |
| POST | `/benchmark` | body `{run_id?, request_ids?, mode?: "quick"\|"deep", runs? ≥ 1}` → `202 {id}`; `422` offline mode, unknown request, bad id or body; `409` already running (CA-10, below) | ready |
| GET | `/benchmark/{id}/results` | the result file (also while running); `404` no such run; `422` bad id (CA-10, below) | ready |
| POST | `/benchmark/{id}/cancel` | `202 {id, status: "cancelling"}`; `409` not running | ready |
| GET | `/benchmark` | every result file, newest first: `[{id, status, mode, live, planned, done, counts, created_at, finished_at, stopped_because, updated_at}]` (FS-08) | ready |
| GET | `/benchmark/{id}/summary` | `{run_id, source, stale, table}`: `table` = metric × system `{metric, system, n, projects, missing, mean, min, max}` from Eda's `summarize()`, the same numbers as `summary.csv` (`n` = requests with a value, `projects` = counted projects with a value; mean, min and max are over the request means, so every request weighs the same, as in the report). `source` is `"summary"` when `<id>_projects.csv` exists (reference tests, ratings, baseline criteria included), else `"results"` (raw metrics only, the others `n = 0`). `stale` = results changed after the summary. Only reads files. `404` no such run, `422` offline file or bad id (FS-08) | ready |

Errors: `{detail: string}` with 404 (unknown id), 409 (not ready), 422 (bad input), 501 (owner + task id).
The UI must show these messages; never hide a 501 behind a fake success.

## Agent executions: stored input and output (CA-08)

Each item of `executions` in `GET /projects/{id}` has two optional fields for the Observatory:

| Field | Type | Meaning |
|---|---|---|
| `input` | object or `null` | What the step received: the payload sent to the agent, or `{files, run_id, round, timeout_seconds}` for a test run |
| `output` | object or `null` | What the step returned (the validated agent answer or the `TestRun`). `null` when the step failed |

Both are previews, not full copies (`backend/core/preview.py`):

- at most 4000 characters as JSON; long strings end with `… [+N chars]`, long lists end with `… [+N items]`
- secrets are replaced with `***`: the configured API key, values of environment variables whose names look secret,
  fields named like `api_key` / `password` / `token`, and strings shaped like keys (`sk-…`, `gsk_…`, `ghp_…`, `Bearer …`)
- projects saved before CA-08 have `null` in both fields

The full code, tests and test output stay in their own routes (`/code`, `/tests`); the previews are only for display.

## Cancel (CA-03)

The core part is ready: `backend/core/orchestrator.py` has `request_cancel(session_id) -> bool`.
The route only has to call it (FS-09):

```python
from ..core.orchestrator import request_cancel

@router.post("/projects/{session_id}/cancel", status_code=202)
def cancel_project(session_id: str):
    st = get_state(session_id)                      # 404 for an unknown id
    if not request_cancel(session_id):
        raise HTTPException(409, f"Project is already {st.session.status}; nothing to cancel")
    return {"id": session_id, "status": "cancelling"}
```

| `request_cancel` returns | When | Suggested answer |
|---|---|---|
| `True` | the project was queued or running; it now ends as `cancelled` | `202` |
| `False` | unknown id, or the project already ended (completed, failed, cancelled) | `404` / `409` |

What happens after `True`:

- The running step is given up at once (its result is dropped), no further step starts and no further model call is made.
- `session.status` becomes `cancelled`, `session.stop_reason` is `Cancelled by the user.`, `session.error` stays empty.
- A `project_cancelled` event is published (see `events.md`); it is a final event, so the event stream ends.
- Everything finished before the cancel (stories, design, code, test runs) stays and is saved.
- The interrupted step is listed in `executions` with status `failed` and the error
  `Cancelled by the user before this step finished.` (no new status value, so no contract change).
- It is safe to call more than once and from any thread. The call returns immediately; the status changes a moment later.

## Benchmark (CA-10)

The runner is ready in `backend/benchmark/runner.py`; the routes only have to call it:

```python
from ..benchmark import runner

@router.post("/benchmark", status_code=202)
async def start_benchmark(body: dict | None = None):          # must be async: it starts a background task
    body = body or {}
    run_id = body.get("run_id") or "bench_" + uuid4().hex[:8]
    try:
        runner.start_benchmark(run_id, body.get("request_ids"), body.get("mode", "quick"),
                               runs=int(body.get("runs", runner.RUNS_PER_REQUEST)))
    except runner.BenchmarkError as exc:
        raise HTTPException(409 if "already running" in str(exc) else 422, str(exc))
    return {"id": run_id}

@router.get("/benchmark/{run_id}/results")
def benchmark_results(run_id: str):
    try:
        data = runner.load_results(run_id)
    except runner.BenchmarkError as exc:
        raise HTTPException(422, str(exc))
    if data is None:
        raise HTTPException(404, "Benchmark run not found")
    return data

@router.post("/benchmark/{run_id}/cancel", status_code=202)   # optional
def cancel_benchmark(run_id: str):
    if not runner.cancel_benchmark(run_id):
        raise HTTPException(409, "This benchmark is not running")
    return {"id": run_id, "status": "cancelling"}
```

`start_benchmark` refuses before anything runs (`BenchmarkError`, message for the user): offline mode
(results must come from live runs), unknown request ids, a bad run id, a run that is already running.
Starting an id that already has a result file continues it; it is refused if the settings changed.

`GET /benchmark/{id}/results` returns the result file as it is, also while the run is going on (it is
rewritten after every project, so polling it shows progress):

| Field | Meaning |
|---|---|
| `run` | `BenchmarkRun`: `id`, `request_ids`, `mode`, `status` (`running`, `completed`, `failed`, `cancelled`), `created_at` |
| `settings` | `live`, `model`, `base_url`, `mode`, `token_budget`, `max_fix_rounds`, `max_output_tokens`, `reasoning_effort`, `llm_timeout_seconds`, `test_timeout_seconds`, `runs_per_request`, `systems`, `python`, `commit`. Never the API key |
| `planned` | number of projects this run will have when it is complete |
| `results` | one row per project, see below |
| `counts` | per system: `rows`, `counted`, `completed`, `failed`, `not_counted` |
| `stopped_because` | text when the run stopped early, else `null` |
| `finished_at` | `null` while running |

Each row is a `BenchmarkResult` (`run_id`, `request_id`, `system`, `metrics`) plus:

| Field | Meaning |
|---|---|
| `run` | 1 … runs per request |
| `status` | `completed`, `failed`, `cancelled`, or `provider_error` (the model API could not be used) |
| `counted` | `false` for `cancelled` and `provider_error`: leave these rows out of every average. They are run again when the benchmark is continued |
| `error`, `stop_reason` | from the project session |
| `session_id`, `tokens`, `seconds`, `started_at`, `finished_at` | the full state is in `evaluation/results/<run_id>/states/<session_id>.json` |

`metrics` comes from `benchmark/metrics.py` (`measure`): a value is `null` when it was not measured, never a guess.


## App interface (web APIs)

After the review, when the project is a FastAPI app and its last test run passed, the Developer writes one
web page for it: `static/index.html` (`backend/agents/app_ui.py`, prompt `backend/prompts/app_ui.md`).

- The page calls the API only with relative `fetch()` paths and loads nothing from outside; answers that break
  this are refused and retried once, like every agent answer.
- The step never fails a project. When it cannot run, an `app_ui_skipped` event gives the reason and the project
  still completes. Tests, review and traceability are exactly the same with or without it.
- The benchmark turns it off (`generate_app_ui = False`), so its numbers do not change.
- The page is **not covered by pytest**. The App tab and the ZIP README say so.
- `POST /projects/{id}/app` writes the final code and the page to a temporary folder and starts
  `uvicorn _agentforge_app:app` on `127.0.0.1` with the test sandbox protections (no server variables or API
  keys, network guard, temporary home). The page is served at `/ui` next to the API. An app stops after
  15 minutes, when it is started again or stopped, when its project is deleted and when AgentForge stops;
  at most 3 run at the same time.
- In the ZIP, `python run_app.py` starts the same thing on port 8001.
