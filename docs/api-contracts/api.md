# API contract (v1)

Base URL `http://localhost:8000/api`. The Vite dev server proxies `/api`, so the browser never needs keys.
Models: `backend/schemas/models.py` (Python) = `frontend/src/types/project.ts` (TypeScript).

| Method | Route | Returns | Status |
|---|---|---|---|
| GET | `/health` | `{status, mode, llm_configured}` | ready |
| POST | `/projects` | body `ProjectRequest` → `202 {id, run_label}` | ready |
| GET | `/projects/history?q=&status=&favorite=` | project rows | ready (search: AF-02) |
| GET | `/projects/{id}` | `{session, requirements, design, executions, fix_rounds, token_budget, counts}`. `token_budget` is the token limit for the project's mode (Quick or Deep, from `.env`) | ready |
| GET | `/projects/{id}/events` | Server-Sent Events, replays past events first | ready |
| GET | `/projects/{id}/graph` | `ProjectGraph` built from the state | ready (modes: RK-08) |
| GET | `/projects/{id}/code?version=` | `{versions, code, tests}`; `409` until code exists; `404` for a version that does not exist | ready |
| GET | `/projects/{id}/tests` | `{runs, fix_rounds, stop_reason}` | ready |
| GET | `/projects/{id}/traceability` | `StoryTrace[]` | ready (warnings: RK-06) |
| GET | `/projects/{id}/review` | `Review`, `409` until ready | ready |
| POST | `/projects/{id}/cancel` | `202 {id, status: "cancelling"}`; `409` when the project already ended (CA-03, below) | ready |
| PATCH | `/projects/{id}` | body `{title?, favorite?}`, `501` until AF-03 | Melike |
| DELETE | `/projects/{id}` | `501` until AF-04 | Melike |
| GET | `/projects/{id}/export?format=json\|markdown\|package` | file text; package is a ZIP download, `501` until AF-07; `422` for any other format | Melike |
| GET | `/benchmark/requests` | evaluation requests | ready |
| POST | `/benchmark` | `501` until CA-10 | Berfin |
| GET | `/benchmark/{id}/results` | `501` until CA-10 / RK-09 | Berfin, Eda |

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
