# Architecture

```
Browser (React, Vite)  ──HTTP/SSE──>  FastAPI (backend/api)
                                         │
                                   Orchestrator (core)
        ┌────────────┬────────────┬────────────┬──────────────┬────────────┐
     Analyst     Architect     Developer      QA tests      Sandbox      Reviewer
      (LLM)        (LLM)         (LLM)          (LLM)       (pytest)       (LLM)
                                    ▲                          │
                                    └──── failing tests ───────┘  (max 1 quick / 3 deep)
                                         │
                        ProjectState  ──save──>  SQLite (database.py)
                                         │
                  traceability + project_graph → /traceability, /graph
```

Pipeline: requirements → design → code → tests → run tests →
bounded fix loop (failing tests → Developer fixes the code, never the tests → run again) →
review → traceability → delivery package.

Reliability: token budget per session (BudgetedLLM), one retry on invalid JSON, per-agent Pydantic
schemas, the user request is fenced as untrusted data, generated code runs only in a temporary folder
with a time limit and without API keys, statuses come only from real pytest results, offline demo
mode clearly labeled.
