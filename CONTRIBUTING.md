# Git workflow

Simple on purpose: one feature branch per developer, pull requests into `develop`, `main` only for releases.

| Branch | Owner | Scope |
|---|---|---|
| `main` | Ezginur (PM) | Release only. Demo freeze on 17 Dec. |
| `develop` | Ezginur (PM) | Integration branch. Must always run in offline mode. |
| `feature/core-ai-system` | Ayşe Berfin | `backend/core/` (except `traceability.py`), `backend/agents/base.py`, `backend/benchmark/baseline.py`, `backend/benchmark/runner.py`, `backend/prompts/baseline.md`, `evaluation/evaluation_runner.py` |
| `feature/code-quality-engine` | Türkan Eda | `backend/agents/developer.py`, `backend/agents/qa.py`, `backend/prompts/developer.md`, `backend/prompts/qa_tests.md`, `backend/core/traceability.py`, `backend/services/project_graph.py`, `backend/benchmark/metrics.py`, `evaluation/requests.json`, `evaluation/reference_tests/` |
| `feature/fullstack-workspace` | Nisa Nur | `frontend/` (except delivery + library folders), `backend/api/`, `backend/main.py` |
| `feature/generative-ai-report` | Azra | `backend/agents/analyst.py`, `backend/agents/architect.py`, `backend/agents/reviewer.py`, `backend/prompts/analyst.md`, `backend/prompts/architect.md`, `backend/prompts/qa_review.md`, `backend/services/delivery.py`, `frontend/src/pages/DeliveryStudio.tsx`, `frontend/src/components/delivery/` |
| `feature/library-export` | Melike | `backend/database.py`, `backend/services/history.py`, `backend/services/export.py`, `frontend/src/pages/ProjectLibrary.tsx`, `frontend/src/components/library/`, `frontend/src/components/ExportMenu.tsx`, `frontend/src/data/requestExamples.ts`, sign-in / sign-up / onboarding / settings pages |

Shared files (`backend/schemas/`, `frontend/src/types/`) belong to nobody alone: see "Contract changes".

## Daily flow

```bash
git checkout feature/<your-branch>
git pull origin develop            # every morning: take the latest integration work
# ... code + tests ...
git add -A && git commit -m "feat: implement requirements analyst agent"
git push
```

Open a pull request `feature/... → develop` when one backlog task is done.

## Commit messages

`type: short description` with type = `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
Examples: `feat: add coverage map validation`, `fix: stop fix loop on repeated failures`, `test: reviewer cannot approve failing tests`.

## Pull request checklist

- [ ] Task id in the title, for example `RK-01 OpenAlex search client`
- [ ] `pytest` passes and `npm run build` passes
- [ ] Offline demo still completes (`pytest backend/tests/test_offline_pipeline.py`)
- [ ] No API keys, `.env` or database files committed
- [ ] Only files you own changed (or the contract change procedure was followed)
- [ ] One teammate reviewed it; the PM merges

## Merge order (dependencies)

1. Contracts (`schemas/`, `types/`) are frozen on 3 Dec.
2. `core-ai-system` and `code-quality-engine` first (the team needs the orchestrator, sandbox, developer and QA).
3. `generative-ai-report` next (analyst, architect and reviewer on top of the core).
4. `fullstack-workspace` and `library-export` merge continuously; the UI uses the offline demo until live data works.
5. 11 Dec: everything integrated in `develop`. 17 Dec: `develop → main`, demo freeze.

## Contract changes

1. Open an issue named `contract: <change>` and tag every affected owner.
2. Change `backend/schemas/` and `frontend/src/types/project.ts` in the same pull request.
3. Update `docs/api-contracts/`. Bump `EVENT_SCHEMA_VERSION` if an event changes shape.

## Definition of done

Code on your branch, tests for it pass, merged into `develop`, visible in the app (or via the API),
the guide's acceptance criteria are met, and the task status is updated in the team sheet.
