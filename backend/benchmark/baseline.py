"""Single-agent baseline.  Owner: Berfin.

Same question, same model, same search access, one agent and one prompt (prompts/baseline.md).
Used only by the Benchmark Lab to compare against the multi-agent pipeline.

TODO(berfin, CA-09): implement run_baseline: search with the same SearchProvider, pass sources to
one LLM call, validate citations with core.citations, return a ResearchState labeled system=single_agent.
"""
from __future__ import annotations

from ..core.state import ResearchState


def run_baseline(state: ResearchState, llm, search) -> ResearchState:
    raise NotImplementedError("Single-agent baseline is not implemented yet (owner: Berfin, task CA-09)")
