# Research events (schema v1.0)

`backend/schemas/events.py`. Sent over SSE as `event: <type>` + `data: <ResearchEvent JSON>`.

```json
{"schema_version": "1.0", "id": "ev_ab12cd34ef", "session_id": "rs_1a2b3c4d",
 "type": "verification_completed", "agent": "verification", "timestamp": "2026-12-09T10:21:04Z",
 "status": "done", "entity_ids": ["C2"],
 "payload": {"claim_status": "conflicting", "rationale": "...", "round": 1}}
```

| type | agent | entity_ids | payload |
|---|---|---|---|
| research_started | orchestrator | | question, run_label |
| agent_started / agent_finished | any | execution id | task |
| plan_created | planner | subquestion ids | objective |
| subquestion_created | planner | SQ id | text |
| source_discovered | discovery | S id, SQ id | title, url |
| evidence_extracted | evidence | E id, S id | text, kind |
| claim_created | evidence | C id, evidence ids | text |
| verification_completed | verification | C id | claim_status, rationale, round |
| contradiction_detected | verification | C id | |
| research_gap_detected | verification / orchestrator | C ids | note? |
| additional_search_started | orchestrator | C id, SQ id | round |
| report_generated | synthesis | cited S ids | invalid_citations |
| research_completed / research_failed / research_cancelled | orchestrator | | error? |

Rules: events are published only when a real step finishes (no timers). The UI rebuilds the graph from
`/graph` after events; it never invents nodes.
