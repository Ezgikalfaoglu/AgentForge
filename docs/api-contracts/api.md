# API contract (v1)

Base URL `http://localhost:8000/api`. The Vite dev server proxies `/api`, so the browser never needs keys.
Models: `backend/schemas/models.py` (Python) = `frontend/src/types/project.ts` (TypeScript).

| Method | Route | Returns | Status |
|---|---|---|---|
| GET | `/health` | `{status, mode, llm_configured}` | ready |
| POST | `/projects` | body `ProjectRequest` → `202 {id, run_label}` | ready |
| GET | `/projects/history?q=&status=&favorite=` | project rows | ready (search: AF-02) |
| GET | `/projects/{id}` | `{session, requirements, design, executions, fix_rounds, counts}` | ready |
| GET | `/projects/{id}/events` | Server-Sent Events, replays past events first | ready |
| GET | `/projects/{id}/graph` | `ProjectGraph` built from the state | ready (modes: RK-08) |
| GET | `/projects/{id}/code?version=` | `{versions, code, tests}`; `409` until code exists | ready |
| GET | `/projects/{id}/tests` | `{runs, fix_rounds, stop_reason}` | ready |
| GET | `/projects/{id}/traceability` | `StoryTrace[]` | ready (warnings: RK-06) |
| GET | `/projects/{id}/review` | `Review`, `409` until ready | ready |
| POST | `/projects/{id}/cancel` | `501` until CA-03 | Berfin |
| PATCH | `/projects/{id}` | body `{title?, favorite?}`, `501` until AF-03 | Melike |
| DELETE | `/projects/{id}` | `501` until AF-04 | Melike |
| GET | `/projects/{id}/export?format=json\|markdown\|package` | file text; package `501` until AF-07 | Melike |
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
