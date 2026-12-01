# Git workflow

Simple on purpose: one feature branch per developer, pull requests into `develop`, `main` only for releases.

| Branch | Owner | Scope |
|---|---|---|
| `main` | Ezginur (PM) | Release only. Demo freeze on 17 Dec. |
| `develop` | Ezginur (PM) | Integration branch. Must always run in offline mode. |
| `feature/core-ai-system` | Ayşe Berfin | `backend/core/`, `backend/agents/verification.py`, `backend/agents/base.py`, `backend/benchmark/baseline.py`, `backend/benchmark/runner.py`, `backend/prompts/verification.md`, `backend/prompts/baseline.md` |
| `feature/research-knowledge-engine` | Türkan Eda | `backend/agents/discovery.py`, `backend/agents/evidence.py`, `backend/services/search.py`, `backend/services/sources.py`, `backend/services/knowledge_graph.py`, `backend/benchmark/metrics.py`, `backend/prompts/evidence.md` |
| `feature/fullstack-workspace` | Nisa Nur | `frontend/` (except report + library folders), `backend/api/` |
| `feature/generative-ai-report` | Azra | `backend/agents/planner.py`, `backend/agents/synthesis.py`, `backend/prompts/planner.md`, `backend/prompts/synthesis.md`, `backend/services/report.py`, `frontend/src/pages/ResearchReport.tsx`, `frontend/src/components/report/` |
| `feature/library-export` | Melike | `backend/database.py`, `backend/services/history.py`, `backend/services/export.py`, `frontend/src/pages/ResearchLibrary.tsx`, `frontend/src/components/library/`, `frontend/src/components/ExportMenu.tsx`, `frontend/src/data/researchExamples.ts`, sign-in / sign-up / onboarding / settings pages |

Shared files (`backend/schemas/`, `frontend/src/types/`) belong to nobody alone: see "Contract changes".

## Daily flow

```bash
git checkout feature/<your-branch>
git pull origin develop            # every morning: take the latest integration work
# ... code + tests ...
git add -A && git commit -m "feat: implement research planner agent"
git push
```

Open a pull request `feature/... → develop` when one backlog task is done.

## Commit messages

`type: short description` with type = `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
Examples: `feat: add evidence graph relationships`, `fix: resolve source deduplication`, `test: validate citation references`.

## Pull request checklist

- [ ] Task id in the title, for example `RK-01 OpenAlex search client`
- [ ] `pytest` passes and `npm run build` passes
- [ ] Offline demo still completes (`pytest backend/tests/test_offline_pipeline.py`)
- [ ] No API keys, `.env` or database files committed
- [ ] Only files you own changed (or the contract change procedure was followed)
- [ ] One teammate reviewed it; the PM merges

## Merge order (dependencies)

1. Contracts (`schemas/`, `types/`) are frozen on 3 Dec.
2. `core-ai-system` and `research-knowledge-engine` first (agents need search + orchestrator).
3. `generative-ai-report` next (planner + synthesis on top of the core).
4. `fullstack-workspace` and `library-export` merge continuously; the UI uses the offline demo until live data works.
5. 11 Dec: everything integrated in `develop`. 17 Dec: `develop → main`, demo freeze.

## Contract changes

1. Open an issue named `contract: <change>` and tag every affected owner.
2. Change `backend/schemas/` and `frontend/src/types/research.ts` in the same pull request.
3. Update `docs/api-contracts/`. Bump `EVENT_SCHEMA_VERSION` if an event changes shape.

## Definition of done

Code on your branch, tests for it pass, merged into `develop`, visible in the app (or via the API),
the guide's acceptance criteria are met, and the task status is updated in the team sheet.
