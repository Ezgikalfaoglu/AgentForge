# API contract (v1)

Base URL `http://localhost:8000/api`. The Vite dev server proxies `/api`, so the browser never needs keys.
Models: `backend/schemas/models.py` (Python) = `frontend/src/types/research.ts` (TypeScript).

| Method | Route | Returns | Status |
|---|---|---|---|
| GET | `/health` | `{status, mode, llm_configured}` | ready |
| POST | `/research` | body `ResearchRequest` → `202 {id, run_label}` | ready |
| GET | `/research/history?q=&status=&favorite=` | session rows | ready (search: AF-02) |
| GET | `/research/{id}` | `{session, plan, executions, counts}` | ready |
| GET | `/research/{id}/events` | Server-Sent Events, replays past events first | ready |
| GET | `/research/{id}/graph` | `ResearchGraph` built from the state | ready (modes: RK-08) |
| GET | `/research/{id}/sources` | `Source[]` | ready |
| GET | `/research/{id}/evidence` | `Evidence[]` | ready |
| GET | `/research/{id}/claims` | `{claims, verification}` | ready |
| GET | `/research/{id}/report` | `ResearchReport`, `409` until ready | ready |
| POST | `/research/{id}/cancel` | `501` until CA-03 | Berfin |
| PATCH | `/research/{id}` | body `{title?, favorite?}`, `501` until AF-03 | Melike |
| DELETE | `/research/{id}` | `501` until AF-04 | Melike |
| GET | `/research/{id}/export?format=json\|markdown\|package` | file text; package `501` until AF-07 | Melike |
| GET | `/benchmark/questions` | evaluation questions | ready |
| POST | `/benchmark` | `501` until CA-10 | Berfin |
| GET | `/benchmark/{id}/results` | `501` until CA-10 / RK-09 | Berfin, Eda |

Errors: `{detail: string}` with 404 (unknown id), 409 (not ready), 422 (bad input), 501 (owner + task id).
The UI must show these messages; never hide a 501 behind a fake success.
