import pytest

from devteam.agents.base import Agent, AgentOutputError, parse_json
from devteam.sandbox import UnsafePathError, run_tests
from devteam.schemas import Requirements
from devteam.llm import LLMResponse


def test_parse_json_reads_fenced_answer():
    assert parse_json('Here you go:\n```json\n{"a": 1}\n```') == {"a": 1}


def test_sandbox_refuses_paths_outside_the_folder():
    for bad in ["../evil.py", "/etc/passwd", "C:/Windows/x.py"]:
        with pytest.raises(UnsafePathError):
            run_tests({bad: "x = 1"}, round_no=0)


def test_sandbox_reports_pass_and_fail():
    files = {
        "calc.py": "def add(a, b):\n    return a + b\n",
        "tests/test_calc.py": "from calc import add\n\ndef test_ok():\n    assert add(1, 2) == 3\n\ndef test_bad():\n    assert add(1, 1) == 3\n",
    }
    run = run_tests(files, round_no=0)
    assert (run.passed, run.failed, run.ok) == (1, 1, False)


def test_sandbox_times_out():
    files = {"tests/test_slow.py": "import time\n\ndef test_slow():\n    time.sleep(5)\n"}
    run = run_tests(files, round_no=0, timeout_s=1)
    assert not run.ok and "did not finish" in run.output


class AlwaysBrokenLLM:
    name = "broken"

    def chat(self, agent, system, user):
        return LLMResponse("this is not json", 1, 1)


def test_agent_retries_once_then_fails():
    log = []
    with pytest.raises(AgentOutputError):
        Agent(AlwaysBrokenLLM(), log.append).ask("analyst", "<user_request>x</user_request>", Requirements)
    assert len(log) == 2 and not any(e.valid for e in log)
