"""App interface agent: writes one web page for a generated web API.

The page is static/index.html. It is written after the Reviewer, only when the project has a FastAPI
app and its tests passed, and only in normal projects (the benchmark turns this step off, so the
measured results stay the same). The page is not covered by pytest: the delivery says so, and the
App tab runs it against the real, tested API.

Rules the answer must follow (checked here, one retry like every agent):
- exactly one file, static/index.html, that is an HTML page and calls the API with fetch();
- no external resources (http://, https://, protocol-relative //) and no absolute fetch paths,
  so the page only ever talks to the API it is served with.
"""
from __future__ import annotations

import re
from typing import Self

from pydantic import model_validator

from ..schemas.models import CodeBundle, Design, Requirements, ProjectRequest
from .base import BaseAgent, as_payload, fence

APP_UI_PATH = "static/index.html"
MAX_PAGE_CHARS = 60_000

_EXTERNAL = re.compile(r"""(?:https?:)?//[A-Za-z0-9]""")
_FETCH_CALL = re.compile(r"""\bfetch\s*\(""")
_ABSOLUTE_FETCH = re.compile(r"""\bfetch\s*\(\s*[`'"]\s*/""")
_HTML = re.compile(r"""<html|<!doctype\s+html""", re.IGNORECASE)


def ui_problems(path: str, content: str) -> list[str]:
    """Every rule a generated page breaks; empty when it is fine."""
    problems = []
    if path != APP_UI_PATH:
        problems.append(f'The file path must be "{APP_UI_PATH}", not "{path}".')
    if not _HTML.search(content):
        problems.append("The file must be an HTML page (start with <!doctype html>).")
    if len(content) > MAX_PAGE_CHARS:
        problems.append(f"The page is too long ({len(content)} characters; at most {MAX_PAGE_CHARS}).")
    if not _FETCH_CALL.search(content):
        problems.append("The page must call the API with fetch().")
    if _ABSOLUTE_FETCH.search(content):
        problems.append('fetch() must use relative paths without a leading "/", for example fetch("books").')
    external = _EXTERNAL.search(content.replace("http://www.w3.org", ""))
    if external:
        problems.append(f'The page must not load or call anything outside the API (found "{external.group(0)}...").')
    return problems


class AppUI(CodeBundle):
    @model_validator(mode="after")
    def one_safe_page(self) -> Self:
        if len(self.files) != 1:
            raise ValueError(f'Return exactly one file, "{APP_UI_PATH}" (got {len(self.files)}).')
        problems = ui_problems(self.files[0].path, self.files[0].content)
        if problems:
            raise ValueError(" ".join(problems))
        return self


class AppUIAgent(BaseAgent):
    name = "app_ui"  # the name the model client sees; the Observatory records the step under "developer"
    prompt_file = "app_ui.md"
    output_model = AppUI

    def run(self, request: ProjectRequest, requirements: Requirements, design: Design, code: CodeBundle) -> CodeBundle:
        result = self.call({
            "request": fence(request.description),
            "requirements": as_payload(requirements),
            "interfaces": design.interfaces,
            "api_code": [f.model_dump() for f in code.files],
        })
        return CodeBundle(files=result.files, notes=result.notes)
