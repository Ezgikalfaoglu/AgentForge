"""Delivery report: what the team built, as Markdown.

Owner: Azra
Task: GA-05

Every number in the report comes from the project state.
Nothing is estimated.
"""

from __future__ import annotations

import ast
import re

from ..core.state import ProjectState

ICON = {
    "passed": "✓ Passed",
    "failing": "✕ Failing",
    "untested": "? Untested",
    "not_run": "○ Not run",
}


def _python_module(path: str) -> str | None:
    """Return a safe Python module name for a root-level file."""

    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.py", path):
        return path[:-3]

    return None


def _parse_python(content: str) -> ast.Module | None:
    """Inspect generated Python without executing it."""

    try:
        return ast.parse(content)
    except SyntaxError:
        return None


def _fastapi_app(tree: ast.Module) -> str | None:
    """Find a standard FastAPI application assignment."""

    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value

        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
            value = node.value

        else:
            continue

        if not isinstance(value, ast.Call):
            continue

        function = value.func

        is_fastapi = (isinstance(function, ast.Name) and function.id == "FastAPI") or (
            isinstance(function, ast.Attribute)
            and isinstance(function.value, ast.Name)
            and function.value.id == "fastapi"
            and function.attr == "FastAPI"
        )

        if is_fastapi:
            for target in targets:
                if isinstance(target, ast.Name):
                    return target.id

    return None


def _has_main_guard(tree: ast.Module) -> bool:
    """Check whether the file has a Python entry point."""

    for node in tree.body:
        if not isinstance(node, ast.If):
            continue

        condition = node.test

        if not isinstance(condition, ast.Compare):
            continue

        if (
            isinstance(condition.left, ast.Name)
            and condition.left.id == "__name__"
            and len(condition.ops) == 1
            and isinstance(condition.ops[0], ast.Eq)
            and len(condition.comparators) == 1
            and isinstance(condition.comparators[0], ast.Constant)
            and condition.comparators[0].value == "__main__"
        ):
            return True

    return False


def _how_to_run(state: ProjectState) -> list[str]:
    """Generate run instructions from the design and code."""

    lines = ["## How to Run", ""]

    if not state.code:
        return lines + [
            "Application code has not been generated yet.",
            "Run instructions are not available.",
            "",
        ]

    design = state.design

    design_text = ""

    if design:
        design_text = " ".join(
            [
                *design.components,
                *design.interfaces,
                design.notes,
                *[f.purpose for f in design.files],
            ]
        ).lower()

    is_api = "fastapi" in design_text or any(
        re.match(
            r"^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+/",
            interface.strip(),
            re.IGNORECASE,
        )
        for interface in (design.interfaces if design else [])
    )

    api_entry = None
    script_entry = None
    detected_imports = set()

    for file in state.code.files:
        module = _python_module(file.path)

        if module is None:
            continue

        tree = _parse_python(file.content)

        if tree is None:
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                detected_imports.update(
                    alias.name.split(".")[0] for alias in node.names
                )

            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                detected_imports.add(node.module.split(".")[0])

        app_name = _fastapi_app(tree)

        if app_name and api_entry is None:
            api_entry = f"{module}:{app_name}"
            is_api = True

        if _has_main_guard(tree) and script_entry is None:
            script_entry = file.path

    dependencies = ["pytest"]

    if is_api:
        dependencies.extend(
            [
                "fastapi",
                "pydantic",
                "uvicorn",
                "httpx",
            ]
        )

    elif "pydantic" in detected_imports:
        dependencies.append("pydantic")

    lines += [
        "From the exported project root, install the required dependencies:",
        "",
        "```bash",
        "python -m pip install " + " ".join(dependencies),
        "```",
        "",
    ]

    if api_entry:
        lines += [
            "Start the API:",
            "",
            "```bash",
            f"python -m uvicorn {api_entry}",
            "```",
            "",
        ]

    elif is_api:
        lines += [
            (
                "The design describes a web API, but a "
                "FastAPI entry point could not be confirmed "
                "from the generated code."
            ),
        ]

    elif script_entry:
        lines += [
            "Python entry file:",
            f"`{script_entry}`",
            "",
            (
                "Check the interfaces and source code for "
                "required command-line arguments before running:"
            ),
            "",
            "```bash",
            f"python {script_entry}",
            "```",
            "",
        ]

    else:
        lines += [
            "No standalone executable entry point was detected.",
            (
                "Import the generated Python modules and "
                "use the interfaces listed in the design."
            ),
            "",
        ]

    if state.tests:
        lines += [
            "Run the generated tests:",
            "",
            "```bash",
            "python -m pytest -q",
            "```",
            "",
        ]

    else:
        lines += [
            "Test files have not been generated yet.",
            "",
        ]

    return lines


def _known_limitations(state: ProjectState) -> list[str]:
    """Report known limitations using the current state."""

    lines = ["## Known Limitations", ""]

    limitations = []

    if state.session.run_label == "offline_demo":
        limitations.append(
            "Offline demo uses fixed agent responses. "
            "It does not measure live LLM generation quality."
        )

    if not state.code:
        limitations.append("Application code has not been generated.")

    if not state.tests:
        limitations.append("Test files have not been generated.")

    last_run = state.last_run

    if last_run is None:
        limitations.append("No test run has been recorded.")

    else:
        if not last_run.ok:
            limitations.append(f"Latest test run {last_run.id} was not successful.")

        if last_run.failed:
            limitations.append(
                f"Latest test run contains {last_run.failed} failed tests."
            )

        if last_run.errors:
            limitations.append(f"Latest test run contains {last_run.errors} errors.")

    traces = {
        criterion.criterion_id: criterion.status
        for story in state.traceability
        for criterion in story.criteria
    }

    if state.requirements:
        required_ids = set(state.requirements.criterion_ids())

        unverified_ids = sorted(
            criterion_id
            for criterion_id in required_ids
            if traces.get(criterion_id) != "passed"
        )

        if unverified_ids:
            limitations.append(
                "Acceptance criteria without confirmed "
                "passing traceability: " + ", ".join(unverified_ids) + "."
            )

    if state.review:
        if state.review.verdict == "changes_requested":
            limitations.append("The reviewer requested changes.")

        limitations.extend(f"Security: {note}" for note in state.review.security_notes)

    else:
        limitations.append("No reviewer verdict has been recorded.")

    if state.session.error:
        limitations.append(f"Session error: {state.session.error}")

    if state.session.stop_reason:
        limitations.append(f"Stop reason: {state.session.stop_reason}")

        if not limitations:
            limitations.append(
                "No additional limitations were recorded "
                "in the current project state. "
                "This does not guarantee defect-free code."
            )

    lines.extend(f"- {limitation}" for limitation in limitations)

    lines.append("")

    if state.review and state.review.comments:
        lines.extend(
            [
                "### Reviewer observations",
                "",
            ]
        )

        lines.extend(f"- {comment}" for comment in state.review.comments)

        lines.append("")

    return lines


def to_markdown(state: ProjectState) -> str:
    """Build a Markdown delivery report from project state."""

    s = state.session

    label = "Offline demo · fixed data" if s.run_label == "offline_demo" else "Live run"

    lines = [
        f"# {s.title}",
        "",
        f"*{label} · mode: {s.request.mode} · tokens used: {s.tokens_used}*",
        "",
        "## Request",
        "",
        s.request.description,
        "",
    ]

    if state.requirements:
        lines += [
            "## Requirements",
            "",
            state.requirements.summary,
            "",
        ]

        for assumption in state.requirements.assumptions:
            lines.append(f"- Assumption: {assumption}")

        lines.append("")

        for story in state.requirements.stories:
            lines.append(f"**{story.id}** {story.story}")

            lines += [
                f"- {criterion.id}: {criterion.text}"
                for criterion in story.acceptance_criteria
            ]

            lines.append("")

    if state.design:
        lines += ["## Design", ""]

        if state.design.components:
            lines += ["Components:", ""]

            lines += [f"- {component}" for component in state.design.components]

            lines.append("")

        lines += [
            "| File | Purpose | Stories |",
            "| --- | --- | --- |",
        ]

        lines += [
            f"| `{file.path}` | {file.purpose} | {', '.join(file.stories)} |"
            for file in state.design.files
        ]

        lines += ["", "Interfaces:", ""]

        lines += [f"- `{interface}`" for interface in state.design.interfaces]

        lines.append("")

        if state.design.notes:
            lines += [
                f"Design notes: {state.design.notes}",
                "",
            ]

    if state.test_runs:
        lines += [
            "## Test runs",
            "",
            "| Run | Round | Passed | Failed | Errors |",
            "| --- | --- | --- | --- | --- |",
        ]

        lines += [
            f"| {run.id} | {run.round} | {run.passed} | {run.failed} | {run.errors} |"
            for run in state.test_runs
        ]

        lines.append("")

    if state.traceability:
        lines += [
            "## Traceability",
            "",
            "| Criterion | Tests | Status |",
            "| --- | --- | --- |",
        ]

        for story_trace in state.traceability:
            for criterion in story_trace.criteria:
                lines.append(
                    f"| {criterion.criterion_id} "
                    f"{criterion.text} | "
                    f"{', '.join(criterion.tests) or '-'} | "
                    f"{ICON[criterion.status]} |"
                )

        lines.append("")

    if state.review:
        lines += [
            "## Review",
            "",
            f"Verdict: **{state.review.verdict}**",
            "",
        ]

        lines += [f"- {comment}" for comment in state.review.comments]

        lines += [f"- Security: {note}" for note in state.review.security_notes]

        lines.append("")

    lines += _how_to_run(state)
    lines += _known_limitations(state)

    if s.stop_reason:
        lines += [
            "## Stopped",
            "",
            s.stop_reason,
            "",
        ]

    return "\n".join(lines)
