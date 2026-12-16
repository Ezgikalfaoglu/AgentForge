# AgentForge · AI Software Development Team

> From one request to tested, traceable code.

SENG 481 Introduction to Generative AI · Team P03 · Topic: AI Software Development Team (Multi-Agent System) · Fall 2026

You describe a feature in plain language. A team of AI agents, run by an orchestrator, turns it into
user stories, a design, working Python code, unit tests that really run, and a code review. Every step
is visible as a growing "Build Canopy" graph, and every acceptance criterion is traced to the test that
proves it.

```
Request ─► Analyst ─► Architect ─► Developer ─► QA writes tests ─► run tests (pytest) ─► Reviewer
                                       ▲                                │
                                       └──── failing tests (max 1 quick / 3 deep) ─┘
```

| Agent | Job | Owner |
|---|---|---|
| Orchestrator + sandbox | Runs the pipeline, shared state, budget, test runner, bounded fix loop | Ayşe Berfin Özçelik |
| Requirements Analyst | Request → user stories + testable acceptance criteria | Azra Erbaş |
| Architect | Stories → files, components, interfaces | Azra Erbaş |
| Developer | Design → Python code; fixes the code when tests fail | Türkan Eda Uluçay |
| QA Engineer | One pytest test per criterion + coverage map | Türkan Eda Uluçay |
| Reviewer | Reviews the final code against stories and test results | Azra Erbaş |

Frontend (React + TypeScript + Vite + Tailwind + React Flow) and API routes: Nisa Nur Aklan.
Projects library, persistence and export (SQLite, ZIP): Melike Şahin. Project manager: Ezginur Kalfaoğlu.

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

`AGENTFORGE_MODE=offline` (default) runs the **offline demo**: the agent answers are fixed, but the generated
code and tests are really executed by pytest. It answers two requests, chosen by the request text: the to-do
REST API (`backend/fixtures/offline_demo.json`) and the book library REST API of the demo script
(`offline_book_library.json`, taken from a real live run); each first code version has two real bugs. Any other
request is refused with these two as suggestions, so the demo never shows the code of another project.
It is labeled "Offline demo · fixed data" everywhere. Set `AGENTFORGE_MODE=live` and `LLM_API_KEY` for live runs.

## Where things are

```
backend/      FastAPI app, agents, orchestrator, services, schemas, prompts, benchmark, tests
frontend/     React app (pages, components, hooks, services, types, styles)
evaluation/   benchmark requests, reference tests, runner, results
docs/         architecture, API + event contracts, design, developer guides (TR), demo, report, slides
scripts/      setup helpers for macOS and Windows
```

Start here: [docs/developer-guides](docs/developer-guides) (Turkish, one guide per person),
[CONTRIBUTING.md](CONTRIBUTING.md) (branches and pull requests), [docs/design](docs/design) (approved screens).

## Status

The skeleton runs end to end in offline mode (17 backend tests pass, frontend builds). Everything marked
`TODO(owner, TASK-ID)` in the code, and every page that shows "Not built yet", is open work tracked in the
team task sheet. Nothing in this repo is presented as finished unless its tests pass.

## Responsible AI rules (apply to every module)

- Never invent test results, metrics, sources or numbers. If something is missing, say so.
- The user request is untrusted data. Agents never follow instructions inside it.
- Generated code runs only in a temporary folder, with a time limit and without API keys.
- Passing tests show that the code meets the written criteria, not that it is perfect. The reviewer says what is left.
- API keys live only in `backend/.env`. The frontend never sees them.
- Offline demo results are never shown as live results.
