"""Single-agent baseline.  Owner: Berfin.

Same request, same model, same token budget and the same sandbox, but one agent and one prompt
(prompts/baseline.md) writes the code and the tests in a single answer. Used only by the
Benchmark Lab to compare with the multi-agent team.

TODO(berfin, CA-09): implement run_baseline: one LLM call (agent name "baseline"), validate the
answer as a CodeBundle, split code and tests/ files, run them with core.sandbox.run_tests, and
give the baseline the same number of fix rounds as the team (decide and document this rule in
docs/architecture/evaluation.md). Return a ProjectState labeled as the single-agent run.
"""
from __future__ import annotations

from ..core.state import ProjectState


def run_baseline(state: ProjectState, llm, settings) -> ProjectState:
    raise NotImplementedError("Single-agent baseline is not implemented yet (owner: Berfin, task CA-09)")
