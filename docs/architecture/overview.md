# Architecture

```
Browser (React, Vite)  ──HTTP/SSE──>  FastAPI (backend/api)
                                         │
                                   Orchestrator (core)
             ┌───────────┬────────────┬──────────────┬─────────────┐
          Planner    Discovery     Evidence      Verification   Synthesis
          (LLM)    (OpenAlex/arXiv)  (LLM)          (LLM+rules)    (LLM)
                                         │
                       ResearchState  ──save──>  SQLite (database.py)
                                         │
                               knowledge_graph → /graph
```

Pipeline: plan → discover per subquestion (parallel) → extract → verify →
bounded loop (insufficient → extra search → extract → verify, max rounds from settings) →
synthesis → citation validation → report.

Reliability: token budget per session (BudgetedLLM), one retry on invalid JSON, per-agent Pydantic
schemas, untrusted-text fencing for paper content, 2-independent-sources rule enforced in code,
offline demo mode clearly labeled.
