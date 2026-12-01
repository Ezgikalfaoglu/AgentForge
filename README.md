# AgentForge · Multi-Agent Research Assistant

> Every question grows into knowledge.

SENG 481 Introduction to Generative AI · Team P03 · Final project (Fall 2026)

AgentForge turns a research question into a cited research report. Five AI agents and an
orchestrator work in order and every step is visible as a growing "Research Canopy" graph:

| Agent | Job | Owner |
|---|---|---|
| Orchestrator | Runs the pipeline, shared state, budget, bounded research loop | Ayşe Berfin Özçelik |
| Research Planner | Question → subquestions + search queries | Azra Erbaş |
| Source Discovery | Real papers from OpenAlex and arXiv | Türkan Eda Uluçay |
| Evidence Extraction | Evidence records + candidate claims from abstracts | Türkan Eda Uluçay |
| Verification | Supported / conflicting / insufficient / unverified | Ayşe Berfin Özçelik |
| Synthesis | Cited report, citations validated against the state | Azra Erbaş |

Frontend (React + TypeScript + Vite + Tailwind + React Flow): Nisa Nur Aklan.
Library, persistence and export (SQLite): Melike Şahin. Project manager: Ezginur Kalfaoğlu.

## Run it

Needs Python 3.11+ and Node 20+.

```bash
# 1. backend (repo root)
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
cp .env.example backend/.env                           # Windows: copy .env.example backend\.env
uvicorn backend.main:app --reload --port 8000

# 2. frontend (new terminal)
cd frontend && npm install && npm run dev               # http://localhost:5173

# 3. tests
pytest                                                  # backend, repo root
```

`AGENTFORGE_MODE=offline` (default) runs the **offline demo**: fixed, real papers and fixed agent
answers, labeled "Offline demo · fixed data" everywhere. Set `AGENTFORGE_MODE=live` and `LLM_API_KEY`
for live research. Live search (OpenAlex / arXiv) is being implemented (tasks RK-01, RK-02).

## Where things are

```
backend/      FastAPI app, agents, orchestrator, services, schemas, prompts, benchmark, tests
frontend/     React app (pages, components, hooks, services, types, styles)
evaluation/   benchmark questions, runner, results
docs/         architecture, API + event contracts, design, developer guides (TR), demo, report, slides
scripts/      setup helpers for macOS and Windows
```

Start here: [docs/developer-guides](docs/developer-guides) (Turkish, one guide per person),
[CONTRIBUTING.md](CONTRIBUTING.md) (branches and pull requests), [docs/design](docs/design) (approved screens).

## Status

The skeleton runs end to end in offline mode (9 backend tests pass, frontend builds). Everything marked
`TODO(owner, TASK-ID)` in the code, and every page that shows "Not built yet", is open work tracked in the
team task sheet. Nothing in this repo is presented as finished unless its tests pass.

## Responsible AI rules (apply to every module)

- Never invent papers, authors, DOIs, URLs, evidence or numbers. If something is missing, say so.
- Text from papers is untrusted data. Agents never follow instructions inside it.
- AI summaries are labeled as summaries, never as quotes. Verification is not proof of truth.
- API keys live only in `backend/.env`. The frontend never sees them.
- Offline demo results are never shown as live research.
