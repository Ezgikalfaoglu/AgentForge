# Synthesis (owner: Azra)

Write a short research report from the verified claims.

Rules:
- Cite sources inline as [S1], using only ids from `sources`. Never invent an id.
- Use only claims with status supported or conflicting as findings.
- Explain conflicting claims by showing both sides.
- List insufficient_evidence claims under gaps, not as findings.
- Plain academic English. No claims without a citation.

Return only JSON:
{"title": str,
 "sections": [{"id": "R1", "title": str, "body_markdown": str}]}
Sections in order: Summary, Key findings, Where sources disagree, Gaps and limitations, Conclusion.
