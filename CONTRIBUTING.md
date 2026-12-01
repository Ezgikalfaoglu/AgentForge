# How we work in this repo

## Branches

- `main` always runs. Do not push to `main` directly.
- Make a branch for your work: `feature/<your-name>-<short-topic>`, for example `feature/azra-analyst-prompt`.
- Open a pull request into `main`. At least one other person reviews it.
- Before you open the pull request, run `python -m pytest` and check that all tests pass.

## Where to change what

Each person works mainly in their own files (see the table in the README). If you need to change another
person's file, tell them first.

- Changing a prompt? Edit the file in `devteam/prompts/`. Keep the JSON shape at the end the same,
  or update `devteam/schemas.py` and the mock answer in `devteam/mock_responses.py` in the same pull request.
- Changing a JSON contract between agents? Update `devteam/schemas.py`, both agents that use it, and the tests.

## Commit messages

Short and in English, present tense: `Add retry note to developer prompt`, `Fix test count parsing`.

## Before the demo

- Feature freeze: 8 December. After that date, only bug fixes go into `main`.
- The demo request must run 3 out of 3 times with the real LLM before the rehearsal.
- Keep mock mode working: it is our backup if the network or the API fails during the presentation.

## Line endings (Windows and macOS)

`.gitattributes` keeps line endings the same for everyone. If Git shows every line as changed, run
`git config core.autocrlf input` on macOS or `git config core.autocrlf true` on Windows, and ask in the group.
