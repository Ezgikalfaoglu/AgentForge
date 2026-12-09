"""Static safety check of generated code.

Owner: Eda
Task: RK-05 (dangerous calls are caught; clean code gives no false alarm)
"""
import json

import pytest

from backend.agents.developer import DeveloperAgent
from backend.core.llm import FIXTURE, LLMResponse
from backend.schemas.models import CodeBundle, Design, Requirements
from backend.services.static_check import check_files, check_source


def kinds(source: str) -> list[tuple[str, str]]:
    return [(f.kind, f.name) for f in check_source("app.py", source)]


# ---- dangerous code is caught ------------------------------------------------------------------
@pytest.mark.parametrize("source, expected", [
    ('eval("1 + 1")', ("dangerous_call", "eval")),
    ('exec("x = 1")', ("dangerous_call", "exec")),
    ('__import__("os")', ("dangerous_call", "__import__")),
    ('compile("1", "f", "eval")', ("dangerous_call", "compile")),
    ('import os\nos.system("rm -rf /")', ("process", "os.system")),
    ('import os\nos.popen("ls")', ("process", "os.popen")),
    ('import os as o\no.execv("/bin/sh", [])', ("process", "os.execv")),
    ('from os import system\nsystem("ls")', ("process", "os.system")),
    ('import subprocess\nsubprocess.run(["ls"])', ("process", "subprocess")),
    ('import subprocess as sp\nsp.Popen(["ls"])', ("process", "subprocess")),
    ('from subprocess import check_output', ("process", "subprocess.check_output")),
    ('import socket', ("network", "socket")),
    ('from socket import create_connection', ("network", "socket.create_connection")),
    ('import requests\nrequests.get("http://x")', ("network", "requests")),
    ('import httpx', ("network", "httpx")),
    ('import urllib.request', ("network", "urllib.request")),
    ('from urllib.request import urlopen', ("network", "urllib.request.urlopen")),
    ('import urllib\nurllib.request.urlopen("http://x")', ("network", "urllib.request.urlopen")),
    ('import http.client', ("network", "http.client")),
    ('from http import client', ("network", "http.client")),
    ('import smtplib', ("network", "smtplib")),
    ('from builtins import eval as e', ("dangerous_call", "builtins.eval")),
])
def test_dangerous_code_is_caught(source, expected):
    assert expected in kinds(source)


def test_findings_name_the_file_and_line():
    [finding] = check_source("storage.py", "x = 1\n\nimport os\nos.system('ls')\n")
    assert (finding.file, finding.line, finding.kind) == ("storage.py", 4, "process")


def test_one_finding_per_problem_not_per_mention():
    assert len(check_source("a.py", "import subprocess\nsubprocess.run(['a'])\nsubprocess.run(['b'])\n")) == 1


def test_dangerous_call_inside_a_function_is_caught():
    source = "def handler(text):\n    return eval(text)\n"
    assert ("dangerous_call", "eval") in kinds(source)


# ---- no false alarms on clean code -------------------------------------------------------------
@pytest.mark.parametrize("source", [
    "model.eval()",
    "import re\nre.compile('a+')",
    "from http import HTTPStatus",
    "from urllib.parse import quote, urlparse",
    "import os\npath = os.path.join('a', 'b')\nos.getenv('HOME')",
    "import json, datetime, uuid, dataclasses",
    "from fastapi import FastAPI, HTTPException\nfrom pydantic import BaseModel",
    "text = 'never call eval or os.system or import socket'",
    "# subprocess and socket are only mentioned in a comment",
    "def eval(x):\n    return x\n\neval(1)",
    "class Store:\n    def exec(self, q):\n        return q\n\nStore().exec('x')",
])
def test_clean_code_gives_no_false_alarm(source):
    assert check_source("app.py", source) == []


def test_offline_demo_code_is_clean():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for key in ("developer", "developer_fix"):
        report = check_files(CodeBundle.model_validate(data[key]).files)
        assert report.ok, report.summary()


def test_syntax_error_is_reported_not_raised():
    [finding] = check_source("broken.py", "def f(:\n")
    assert finding.kind == "unparsable"


def test_only_python_files_are_parsed():
    report = check_files(CodeBundle(files=[{"path": "README.md", "content": "run eval( now"}]).files)
    assert report.ok and report.checked_files == ["README.md"]


def test_review_input_is_plain_data():
    report = check_files(CodeBundle(files=[{"path": "app.py", "content": "eval('1')"}]).files)
    assert report.as_review_input() == [
        {"file": "app.py", "line": 1, "kind": "dangerous_call", "name": "eval", "message": "calls eval()"}]


# ---- the Developer reports findings --------------------------------------------------------------
class FakeLLM:
    name = "fake-llm"

    def __init__(self, text: str):
        self.text = text

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        return LLMResponse(text=self.text)


def test_developer_notes_show_static_findings():
    req = Requirements(summary="s", assumptions=[], stories=[
        {"id": "US-1", "story": "As a user ...", "acceptance_criteria": [{"id": "US-1.1", "text": "t"}]}])
    design = Design(components=["API"], interfaces=["run"], files=[{"path": "app.py", "purpose": "p"}])
    answer = json.dumps({"files": [{"path": "app.py", "content": "import os\nos.system('ls')\n"}], "notes": "done"})
    agent = DeveloperAgent(FakeLLM(answer))
    bundle = agent.run(req, design)
    assert not agent.last_static_check.ok
    assert "Static safety check" in bundle.notes and "os.system" in bundle.notes
