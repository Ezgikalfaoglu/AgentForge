# AgentForge: AI Software Development Team (P03)

A multi-agent system for the SENG 481 Introduction to Generative AI final project.
You describe a feature in plain language. Four AI agents, run by an orchestrator, turn it into
user stories, a design, working Python code, unit tests and a review report.

```
Request ─► Analyst ─► Architect ─► Developer ─► QA writes tests ─► run tests ─► QA review
                                       ▲                               │
                                       └──── failed tests (max 3) ─────┘
```

| Agent | What it does | Code | Prompt | Owner |
| --- | --- | --- | --- | --- |
| Orchestrator | Runs the agents in order, keeps the shared state, applies stop rules | `devteam/orchestrator.py`, `devteam/state.py`, `devteam/llm.py`, `app.py` | | Nisa Nur Aklan |
| Requirements Analyst | Request → user stories + acceptance criteria | `devteam/agents/analyst.py` | `devteam/prompts/analyst.md` | Azra Erbaş |
| Architect | User stories → components, file plan, interfaces | `devteam/agents/architect.py` | `devteam/prompts/architect.md` | Melike Şahin |
| Developer | Design → source code, fixes code when tests fail | `devteam/agents/developer.py` | `devteam/prompts/developer.md` | Türkan Eda Uluçay |
| QA & Review | Writes pytest tests, reviews the final code | `devteam/agents/qa_reviewer.py`, `devteam/sandbox.py`, `eval/` | `devteam/prompts/qa_tests.md`, `qa_review.md` | Ayşe Berfin Özçelik |

Project manager: Ezginur Kalfaoğlu.

**Team guides (setup for your computer, your branch, your tasks):**
[Nisa Nur](docs/team/nisa-nur.md) · [Azra](docs/team/azra.md) · [Melike](docs/team/melike.md) ·
[Eda](docs/team/eda.md) · [Berfin](docs/team/berfin.md) · [Ezginur (PM)](docs/team/ezgi.md)

## Setup

You need **Python 3.10 or newer** (3.11 or 3.12 is best) and **Git**.

### macOS

```bash
git clone https://github.com/Ezgikalfaoglu/AgentForge.git
cd AgentForge
bash scripts/setup_mac.sh
source .venv/bin/activate
```

### Windows (PowerShell)

```powershell
git clone https://github.com/Ezgikalfaoglu/AgentForge.git
cd AgentForge
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
.\.venv\Scripts\Activate.ps1
```

If PowerShell says "running scripts is disabled", run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Check that it works

```bash
python -m pytest        # 11 tests, all should pass
streamlit run app.py    # opens http://localhost:8501 in the browser
```

The app starts in **mock mode**: it gives fixed answers for the demo request, so it works without an API key.
Use it for rehearsals and as a backup during the live demo.

## Use a real LLM

Open `.env` (the setup script made it from `.env.example`) and set:

```
LLM_PROVIDER=openai
LLM_API_KEY=your-key
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile
```

Any OpenAI-compatible API works: Groq, OpenAI, OpenRouter, or a local model with Ollama
(`LLM_BASE_URL=http://localhost:11434/v1`). Agree as a team on **one** provider and model for the demo and
the evaluation, so the numbers in the report match what we show.

Never commit `.env`. It is in `.gitignore`.

## Stop rules (`.env`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `MAX_FIX_ROUNDS` | 3 | How many times failed tests go back to the Developer agent |
| `TOKEN_BUDGET` | 60000 | The run stops when the agents have used this many tokens |
| `TEST_TIMEOUT_SECONDS` | 60 | Generated tests are stopped after this time |

## Evaluation

```bash
python eval/run_eval.py              # all 20 requests in examples/requests.txt
python eval/run_eval.py --limit 5    # first 5 only
```

It prints the task success rate, the pass rate on the first try and at the end, and the average number of fix
rounds, and saves a CSV in `eval/`. Run it with a real LLM: in mock mode every request gets the same demo answer.

## Project structure

```
app.py                  Streamlit web UI
devteam/
  orchestrator.py       agent order, fix loop, stop rules
  state.py              shared project state, report, zip export
  llm.py                OpenAI-compatible client, mock client, token budget
  mock_responses.py     fixed answers for mock mode
  sandbox.py            runs generated tests in a temporary folder with a timeout
  schemas.py            JSON contracts between agents (Pydantic)
  agents/               one file per agent
  prompts/              one system prompt per agent
eval/run_eval.py        evaluation on the sample requests
examples/requests.txt   20 sample requests
tests/                  tests for our own system (mock LLM, no API key)
docs/                   architecture notes and the demo script
scripts/                setup scripts for macOS and Windows
```

## Safety notes

- The user request is passed to the Analyst inside `<user_request>` tags as data, and the prompt says not to follow
  instructions inside it.
- File paths from the model are checked: no absolute paths and no `..`.
- Generated code runs in a temporary folder with a time limit, and API keys are removed from its environment.
  This is not a full security sandbox. It is fine for our own demo requests; do not expose the app publicly.
