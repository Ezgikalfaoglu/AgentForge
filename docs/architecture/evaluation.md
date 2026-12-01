# Evaluation method (Single agent vs AgentForge)

Questions: `evaluation/questions.json` (10). Each system runs every question 3 times with the same model,
the same search access and the same token budget. Results go to `evaluation/results/<run_id>.json`.

| Metric | How | Owner |
|---|---|---|
| Citation validity | cited ids that exist in the state / all citations | Eda (implemented) |
| Source relevance | 0–2 rubric per source by two raters (0 off-topic, 1 related, 2 directly answers) | Eda |
| Unsupported claim rate | report claims without linked evidence / all report claims | Eda |
| Research coverage | planned subquestions answered in the report / all subquestions | Eda |
| Evidence traceability | claims traceable to evidence + source / all claims | Eda |
| Execution time | start → report, seconds | Eda |
| Token consumption | sum over LLM calls | Berfin (accounting), Eda (metric) |
| Completion rate | completed runs / all runs | Eda |
| Research iterations | extra search rounds | Eda |

Human-judged: source relevance and the 1–5 quality rubric (coverage, correctness, citation fit), two raters,
blind to the system. Store ratings in `evaluation/results/ratings.csv`.
Never fill a number by hand. Report only what the runs produced, including results that do not favor AgentForge.
