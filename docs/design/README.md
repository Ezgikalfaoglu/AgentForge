# Design · AgentForge "Pastel-Pop"

Approved on 2 Dec 2026, updated on 3 Dec 2026 for the AI Software Development Team topic. 12 screens. Open any file in `preview/` in a browser (works offline except fonts).

| # | Screen | Preview | Screenshot | Builder |
|---|---|---|---|---|
| 00 | Design system | preview/00-design-system.html | ../../frontend/public/design/00-design-system.png | everyone |
| 01 | Sign in | preview/01-sign-in.html | …/01-sign-in.png | Melike |
| 02 | Create account | preview/02-sign-up.html | …/02-sign-up.png | Melike |
| 03 | Onboarding | preview/03-onboarding.html | …/03-onboarding.png | Melike |
| 04 | Home · New project | preview/04-home.html | …/04-home.png | Nisa |
| 05 | Live workspace | preview/05-workspace.html | …/05-workspace.png | Nisa |
| 06 | Traceability map | preview/06-traceability.html | …/06-traceability.png | Nisa |
| 07 | Delivery studio | preview/07-delivery-studio.html | …/07-delivery-studio.png | Azra |
| 08 | Projects | preview/08-library.html | …/08-library.png | Melike |
| 09 | Agent observatory | preview/09-observatory.html | …/09-observatory.png | Nisa |
| 10 | Benchmark lab | preview/10-benchmark-lab.html | …/10-benchmark-lab.png | Nisa |
| 11 | Settings | preview/11-settings.html | …/11-settings.png | Melike |

`source/` holds the original canvas files. `tokens.css` holds every color, radius and component class;
the same values are in `frontend/tailwind.config.js`.

## Rules
- Font: Plus Jakarta Sans everywhere; JetBrains Mono only for JSON and ids.
- Colors: indigo #5B5BFF (actions), mint #2DD4A4, lemon #FFD23F, peach #FF8A5B, pink #FF5C9A, ink #1B1E3C, page #F4F6FF.
- Agent colors: Orchestrator ink, Analyst indigo, Architect mint, Developer lemon, QA peach, Reviewer pink.
- Test / trace status = color + icon + word: Passed ✓ mint, Failing ✕ peach, Untested ? lemon, Not run ○ grey, Changes requested ! pink.
- One primary button per screen. Plain labels ("Running tests", not "Executing QA pipeline").
- Sample data in previews is labeled. The real app shows real data or an honest empty / error state.
