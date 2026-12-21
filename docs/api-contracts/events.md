# Project events (schema v1.0)

`backend/schemas/events.py`. Sent over SSE as `event: <type>` + `data: <ProjectEvent JSON>`.

```json
{"schema_version": "1.0", "id": "ev_ab12cd34ef", "session_id": "pj_1a2b3c4d",
 "type": "test_run_completed", "agent": "qa", "timestamp": "2026-12-09T10:21:04Z",
 "status": "warning", "entity_ids": ["R1"],
 "payload": {"round": 0, "passed": 4, "failed": 2, "errors": 0, "ok": false, "results": [...]}}
```

| type | agent | entity_ids | payload |
|---|---|---|---|
| project_started | orchestrator | | description, mode, run_label |
| agent_started / agent_finished | any | execution id | task |
| requirements_created | analyst | story ids | summary |
| story_created | analyst | story id | story, criteria |
| design_created | architect | file paths | components, interfaces |
| file_planned | architect | path, story ids | purpose |
| code_generated | developer | file paths | version, notes |
| tests_written | qa | test file paths | tests |
| test_run_completed | qa / orchestrator | run id | qa: round, passed, failed, errors, ok, results. orchestrator (fix loop stopped while tests fail): note, stop_code (`round_limit`, `no_progress`), round, fix_rounds, failing, ok=false |
| fix_round_started | orchestrator | last run id | round, failing |
| traceability_updated | qa | story ids | stories (id → status) |
| review_completed | reviewer | | verdict, comments, security_notes |
| package_ready | orchestrator | code file paths | |
| project_completed / project_failed / project_cancelled | orchestrator | failed execution id (failed only); interrupted execution id (cancelled, if a step was running) | tests_ok, verdict / error, reason (`budget`, `timeout`, `error`, `save`), failed_agent, used + budget (reason `budget`) / note, interrupted_agent, interrupted_task (both `null` when cancelled between steps), completed_steps |
| budget_warning | orchestrator | execution id that crossed the line | used, budget, remaining, percent, note. Sent once per project at 80% of the token budget |
| app_ui_created | developer | `static/index.html` | notes. The web page for a tested web API, written after the review |
| app_ui_skipped | developer | — | reason. No page: not a web API, tests did not pass, or the page could not be built (status `warning`). Never fails the project |

Rules: events are published only when a real step finishes (no timers). The UI rebuilds the graph from
`/graph` after events; it never invents nodes. Test statuses come only from real pytest runs.
