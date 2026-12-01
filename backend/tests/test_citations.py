from backend.core.citations import validate_report
from backend.schemas.models import ReportSection, ResearchReport


def test_invalid_citation_is_flagged():
    r = ResearchReport(title="t", sections=[ReportSection(id="R1", title="x", body_markdown="A [S1] and B [S9].")])
    out = validate_report(r, {"S1"})
    assert out.references == ["S1"] and out.invalid_citations == ["S9"]
