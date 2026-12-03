"""Exports.  Owner: Melike.

TODO(melike, AF-06): Markdown export: add the run label at the top and the file list at the end.
TODO(melike, AF-07): project package (zip): every code file, the tests, DELIVERY.md, session.json
and a README with the pytest command.
"""
from __future__ import annotations

from ..core.state import ProjectState
from . import delivery


def export_json(state: ProjectState) -> str:
    return state.model_dump_json(indent=2)


def export_markdown(state: ProjectState) -> str:
    # Baseline so the API works today. Melike owns the final format.
    return delivery.to_markdown(state)


def export_package(state: ProjectState) -> bytes:
    raise NotImplementedError("Project package export is not implemented yet (owner: Melike, task AF-07)")
