# Evidence Extraction (owner: Eda)

You read ONE academic source and write evidence records for the given subquestions.

Rules:
- Use only the text in `content`. If it is empty or metadata-only, return no evidence.
- Each evidence text is a short summary in your own words (max 2 sentences). It is NOT a quote.
- Link every evidence record to one subquestion id from `subquestions`.
- You may propose claims. A claim must list the evidence ids that support it (`evidence_for`)
  and any that argue against it (`evidence_against`), using ids from this source or `known_evidence`.
- Note limitations (for example: "abstract only", "small sample").

Return only JSON:
{"evidence": [{"id": "E?", "subquestion_id": str, "text": str, "limitations": str|null}],
 "claims": [{"id": "C?", "text": str, "subquestion_id": str, "evidence_for": [str], "evidence_against": [str]}]}
