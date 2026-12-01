# Live demo script (about 7 minutes)

Before the presentation: laptop charged, app running (`streamlit run app.py`), browser zoom at 125%,
real LLM set in `.env`, hotspot ready, backup video on the desktop. Mock mode is the second backup.

| # | Step | Presenter | Time | What to show |
| --- | --- | --- | --- | --- |
| 1 | Scenario and request | Ezginur | 0:20 | Paste the demo request: "Build a to-do list REST API with add, list and delete, plus unit tests." Click **Run the team**. |
| 2 | Analyst | Azra | 1:00 | Timeline: Analyst done. Tab **User stories**: stories and acceptance criteria. |
| 3 | Architect | Melike | 1:00 | Tab **Design**: components, file table, interfaces. |
| 4 | Developer | Eda | 1:15 | Tab **Code**: the generated files and how they follow the design. |
| 5 | QA and fix loop | Berfin | 1:30 | Tab **Tests**: round 0 has failed tests, the Developer fixes them, the last round passes. Tab **Review**. |
| 6 | Under the hood | Nisa Nur | 1:15 | Tab **Under the hood**: one system prompt, the JSON answer, token count, number of LLM calls. |
| 7 | Wrap-up | Ezginur | 0:20 | Tab **Download**: zip with code, tests and report. Back to the slides. |

If the LLM is slow or fails: switch `.env` to `LLM_PROVIDER=mock`, restart the app and continue, or play the backup video.
