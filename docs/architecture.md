# Architecture

## Components

| Component | File | Responsibility |
| --- | --- | --- |
| Web UI | `app.py` | Takes the request, shows the live agent timeline, the outputs and the "under the hood" log |
| Orchestrator | `devteam/orchestrator.py` | Runs the agents in a fixed order, owns the shared state, stops loops |
| Shared state | `devteam/state.py` | One `ProjectState` object: request, requirements, design, code, tests, test runs, review, log |
| LLM client | `devteam/llm.py` | One OpenAI-compatible client for all agents, a mock client, and a token budget wrapper |
| Agents | `devteam/agents/` | Analyst, Architect, Developer, QA & Review |
| Sandbox | `devteam/sandbox.py` | Writes the generated files to a temporary folder and runs pytest with a timeout |

## Generative AI techniques

1. **Role prompting.** Every agent has its own system prompt in `devteam/prompts/`: role, goal, rules and output format.
2. **Structured hand-offs.** Each agent returns one JSON object that must match a Pydantic schema in
   `devteam/schemas.py`. If it does not, the agent gets the error and one retry.
3. **Shared project state.** The Orchestrator keeps one state. Each agent receives only the parts it needs.
4. **Self-correction loop.** When tests fail, the pytest output goes back to the Developer agent, up to `MAX_FIX_ROUNDS`.

## Data flow

1. Analyst: `<user_request>` → `Requirements` (summary, user stories, acceptance criteria)
2. Architect: `Requirements` → `Design` (components, files, interfaces)
3. Developer: `Requirements` + `Design` → `CodeBundle`
4. QA: `Requirements` + `Design` + `CodeBundle` → `TestBundle` (only files under `tests/`)
5. Sandbox: code + tests → `TestRun`. If it fails and rounds are left: Developer gets the failed output → new `CodeBundle` → step 5 again
6. QA: final code + last `TestRun` → `Review`

## Stop rules

- `MAX_FIX_ROUNDS` limits the fix loop.
- `TOKEN_BUDGET` stops the whole run when the agents have used that many tokens.
- `TEST_TIMEOUT_SECONDS` stops generated tests that hang.
- An agent that returns invalid JSON twice stops the run with a clear error.
