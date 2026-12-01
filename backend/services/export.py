"""Exports.  Owner: Melike.

TODO(melike, AF-06): Markdown export with the run label and references.
TODO(melike, AF-07): research package (zip: report.md, session.json, sources.csv, graph.json).
"""
from __future__ import annotations

from ..core.state import ResearchState
from . import report


def export_json(state: ResearchState) -> str:
    return state.model_dump_json(indent=2)


def export_markdown(state: ResearchState) -> str:
    # Baseline so the API works today. Melike owns the final format.
    return report.to_markdown(state)


def export_package(state: ResearchState) -> bytes:
    raise NotImplementedError("Research package export is not implemented yet (owner: Melike, task AF-07)")
