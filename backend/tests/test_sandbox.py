"""CA-06: what the test sandbox protects against. Every case really runs pytest in a temporary folder."""
import os
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from backend.core.sandbox import MAX_OUTPUT_CHARS, UnsafePathError, run_tests, safe_path

CODE = "def add(a, b):\n    return a + b\n"
TEST = "from calc import add\n\ndef test_ok():\n    assert add(1, 2) == 3\n\ndef test_bad():\n    assert add(1, 1) == 3\n"
PROJECT = {"calc.py": CODE, "tests/test_calc.py": TEST}  # 1 passing test, 1 failing test
posix_only = pytest.mark.skipif(os.name == "nt", reason="checks process ids the POSIX way")


def one_test(body: str, imports: str = "") -> dict[str, str]:
    lines = "\n".join("    " + line for line in body.strip().splitlines())
    return {"tests/test_it.py": f"{imports}\n\ndef test_it():\n{lines}\n"}


def has_ipv6() -> bool:
    """Some machines and containers have no IPv6 at all: there an IPv6 socket cannot even be created."""
    if not socket.has_ipv6:
        return False
    try:
        socket.socket(socket.AF_INET6, socket.SOCK_STREAM).close()
        return True
    except OSError:
        return False


needs_ipv6 = pytest.mark.skipif(not has_ipv6(), reason="this machine has no IPv6, so there is nothing to block")


def is_zombie(pid: int) -> bool:
    """A killed process whose parent has not collected it yet. It runs no code; in a container without
    an init process such entries stay in the process table until the container ends."""
    stat = Path(f"/proc/{pid}/stat")
    try:
        if stat.exists():  # Linux
            return stat.read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] == "Z"
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace").stdout
        return state.strip().startswith("Z")
    except (OSError, IndexError):
        return False


def alive(pid: int) -> bool:
    """True while the process can still run code."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return not is_zombie(pid)


def stopped(pid: int, within: float = 3.0) -> bool:
    """The kill is sent before run_tests returns; the system may need a moment to finish it."""
    deadline = time.monotonic() + within
    while alive(pid):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)
    return True


@posix_only
def test_a_killed_but_uncollected_process_does_not_count_as_running():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    assert alive(child.pid) and not is_zombie(child.pid)
    child.kill()
    time.sleep(0.3)  # killed, and this test has not collected it yet: a zombie
    assert is_zombie(child.pid) and not alive(child.pid)
    child.wait()
    assert not alive(child.pid)


# ---- results ------------------------------------------------------------------------------------------
def test_counts_and_per_test_results():
    run = run_tests(PROJECT, "R1", 0, timeout_s=60)
    assert (run.passed, run.failed, run.errors, run.ok) == (1, 1, 0, False)
    assert {r.name: r.outcome for r in run.results} == {"test_ok": "passed", "test_bad": "failed"}
    assert (run.id, run.round) == ("R1", 0)


def test_all_passing_is_ok():
    run = run_tests({"calc.py": CODE, **one_test("assert add(2, 2) == 4", "from calc import add")}, "R2", 1)
    assert run.ok and (run.passed, run.failed, run.errors) == (1, 0, 0)


def test_import_error_is_an_error_not_a_pass():
    run = run_tests({"tests/test_x.py": "import missing_module\n\ndef test_a():\n    pass\n"}, "R1", 0)
    assert not run.ok and run.errors >= 1


def test_syntax_error_in_the_code_is_an_error_not_a_pass():
    run = run_tests({"calc.py": "def add(a, b)\n    return a + b\n", "tests/test_calc.py": TEST}, "R1", 0)
    assert not run.ok and run.errors >= 1 and run.passed == 0


def test_no_tests_at_all_is_not_ok():
    run = run_tests({"calc.py": CODE}, "R1", 0)
    assert not run.ok and run.passed == 0


def test_python_and_pytest_versions_are_recorded():
    run = run_tests(PROJECT, "R1", 0)
    assert run.python_version == platform.python_version()
    assert run.pytest_version == pytest.__version__
    broken = run_tests({"tests/test_x.py": "import missing_module\n"}, "R1", 0)
    assert (broken.python_version, broken.pytest_version) == (run.python_version, run.pytest_version)


def test_tests_at_the_top_level_still_run_when_there_is_no_tests_folder():
    run = run_tests({"calc.py": CODE, "test_calc.py": TEST}, "R1", 0)
    assert (run.passed, run.failed) == (1, 1)


# ---- unsafe file paths --------------------------------------------------------------------------------
@pytest.mark.parametrize("path", ["../evil.py", "/etc/passwd", "C:/x.py", "", "tests/../../evil.py",
                                  "..\\evil.py", "C:\\x.py", "   ", "a/../../b.py"])
def test_unsafe_paths_are_refused(path):
    with pytest.raises(UnsafePathError):
        run_tests({path: "x = 1"}, "R1", 0)


def test_one_unsafe_path_stops_the_whole_run_before_anything_runs(tmp_path):
    marker = tmp_path / "ran.txt"
    files = {"tests/test_a.py": f"open({str(marker)!r}, 'w', encoding='utf-8').write('x')\n\ndef test_a():\n    pass\n",
             "../evil.py": "x = 1"}
    with pytest.raises(UnsafePathError):
        run_tests(files, "R1", 0)
    assert not marker.exists()


def test_safe_path_stays_inside_the_root(tmp_path):
    assert safe_path(tmp_path, "pkg\\mod.py") == tmp_path / "pkg" / "mod.py"
    assert safe_path(tmp_path, "tests/test_a.py").is_relative_to(tmp_path)


# ---- time limit ---------------------------------------------------------------------------------------
def test_endless_loop_is_stopped_at_the_time_limit():
    started = time.monotonic()
    run = run_tests(one_test("while True:\n    pass"), "R1", 0, timeout_s=2)
    assert time.monotonic() - started < 15
    assert not run.ok and (run.passed, run.failed, run.errors) == (0, 0, 1) and run.results == []
    assert "did not finish within 2 seconds" in run.output
    assert run.python_version and run.pytest_version


@posix_only
def test_processes_started_by_the_tests_die_with_the_time_limit(tmp_path):
    pid_file = tmp_path / "child.pid"
    body = (f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
            f"open({str(pid_file)!r}, 'w', encoding='utf-8').write(str(child.pid))\n"
            "while True:\n    pass")
    run = run_tests(one_test(body, "import subprocess, sys"), "R1", 0, timeout_s=3)
    assert not run.ok
    assert stopped(int(pid_file.read_text(encoding="utf-8")))


@posix_only
def test_processes_left_behind_by_passing_tests_are_stopped_too(tmp_path):
    pid_file = tmp_path / "child.pid"
    body = (f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
            f"open({str(pid_file)!r}, 'w', encoding='utf-8').write(str(child.pid))")
    run = run_tests(one_test(body, "import subprocess, sys"), "R1", 0)
    assert run.ok
    assert stopped(int(pid_file.read_text(encoding="utf-8")))


def test_non_ascii_text_works_the_same_on_every_os():
    """Generated code often opens files without an encoding. Windows would use its code page (cp1254 on a
    Turkish machine) and break on characters outside it; the sandbox runs Python in UTF-8 mode instead."""
    text = "Ayşe çığ öğün → ✓ 日本"
    body = (f"open('notes.txt', 'w').write({text!r})\n"
            f"assert open('notes.txt').read() == {text!r}\n"
            f"print({text!r})\n"
            "assert sys.flags.utf8_mode == 1")
    files = {"app.py": f"GREETING = {text!r}\n",
             **one_test(body + f"\nfrom app import GREETING\nassert GREETING == {text!r}", "import sys")}
    run = run_tests(files, "R1", 0)
    assert run.ok, run.output


def test_temporary_folder_is_deleted_after_the_run(tmp_path):
    where = tmp_path / "cwd.txt"
    run = run_tests(one_test(f"open({str(where)!r}, 'w', encoding='utf-8').write(os.getcwd())", "import os"), "R1", 0)
    assert run.ok
    folder = where.read_text(encoding="utf-8")
    assert "agentforge-" in folder and not os.path.exists(folder)


# ---- secrets ------------------------------------------------------------------------------------------
SECRETS = {"LLM_API_KEY": "sk-llm-secret", "OPENAI_API_KEY": "sk-openai-secret", "GROQ_API_KEY": "gsk-secret",
           "ANTHROPIC_API_KEY": "sk-ant-secret", "AGENTFORGE_MODE": "live", "DB_PATH": "/secret/agentforge.db",
           "GITHUB_TOKEN": "ghp-secret", "AWS_SECRET_ACCESS_KEY": "aws-secret", "SOME_OTHER_PASSWORD": "hunter2-secret"}


def test_no_server_variable_reaches_the_generated_code(monkeypatch):
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    body = (f"for name in {sorted(SECRETS)!r}:\n"
            "    assert name not in os.environ, name\n"
            "assert not [k for k, v in os.environ.items() if 'secret' in v.lower()]")
    run = run_tests(one_test(body, "import os"), "R1", 0)
    assert run.ok, run.output


def test_secrets_do_not_appear_in_the_recorded_output(monkeypatch):
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    run = run_tests(one_test("print(sorted(os.environ.items()))\nassert False", "import os"), "R1", 0)
    assert not run.ok and "PYTHONPATH" in run.output  # the environment really was printed
    assert not any(value in run.output for value in SECRETS.values())


def test_home_and_temp_point_into_the_sandbox_not_at_the_real_user(monkeypatch):
    body = ("for name in ('HOME', 'TMPDIR'):\n"
            "    assert 'agentforge-' in os.environ[name], os.environ[name]\n"
            "assert 'agentforge-' in tempfile.gettempdir()")
    run = run_tests(one_test(body, "import os, tempfile"), "R1", 0)
    assert run.ok, run.output


# ---- network ------------------------------------------------------------------------------------------
BLOCKED = "Network access is disabled in the AgentForge test sandbox."


@pytest.mark.parametrize("body", [
    "socket.create_connection(('93.184.216.34', 80), timeout=2)",
    "socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(('93.184.216.34', 80))",
    "socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect_ex(('93.184.216.34', 80))",
    "socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b'x', ('8.8.8.8', 53))",
    pytest.param("socket.socket(socket.AF_INET6, socket.SOCK_STREAM).connect(('2606:4700:4700::1111', 80))",
                 marks=needs_ipv6),
    "socket.getaddrinfo('example.com', 80)",
    "socket.gethostbyname_ex and socket.create_connection(('example.com', 80), timeout=2)",
])
def test_connections_that_leave_this_computer_are_refused(body):
    test = f"with pytest.raises(PermissionError, match='Network access is disabled'):\n    {body}"
    run = run_tests(one_test(test, "import socket, pytest"), "R1", 0)
    assert run.ok, run.output


def test_http_request_fails_and_says_why():
    body = "urllib.request.urlopen('http://example.com', timeout=2)"
    run = run_tests(one_test(body, "import urllib.request"), "R1", 0)
    assert not run.ok and BLOCKED in run.output


def test_loopback_still_works():
    body = ("server = socket.socket(); server.bind(('127.0.0.1', 0)); server.listen(1)\n"
            "client = socket.create_connection(server.getsockname(), timeout=2)\n"
            "peer, _ = server.accept(); client.sendall(b'hi')\n"
            "assert peer.recv(2) == b'hi'\n"
            "assert socket.getaddrinfo('localhost', 80)")
    run = run_tests(one_test(body, "import socket"), "R1", 0)
    assert run.ok, run.output


def test_python_processes_started_by_the_tests_are_guarded_too():
    body = ("code = \"import socket; socket.create_connection(('93.184.216.34', 80), timeout=2)\"\n"
            "done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)\n"
            "assert done.returncode != 0 and 'Network access is disabled' in done.stderr, done.stderr")
    run = run_tests(one_test(body, "import subprocess, sys"), "R1", 0)
    assert run.ok, run.output


def test_generated_sitecustomize_cannot_replace_the_guard():
    files = {"sitecustomize.py": "import socket\nGUARD_REPLACED = True\n",
             **one_test("with pytest.raises(PermissionError):\n    socket.create_connection(('93.184.216.34', 80), timeout=2)",
                        "import socket, pytest")}
    assert run_tests(files, "R1", 0).ok


# ---- generated code cannot change which tests run ---------------------------------------------------------
SKIP_EVERYTHING = "def pytest_collection_modifyitems(items):\n    items[:] = [i for i in items if i.name == 'test_ok']\n"


def test_generated_root_conftest_cannot_switch_tests_off():
    run = run_tests({**PROJECT, "conftest.py": SKIP_EVERYTHING}, "R1", 0)
    assert (run.passed, run.failed, run.ok) == (1, 1, False)


@pytest.mark.parametrize("name, content", [
    ("pytest.ini", "[pytest]\naddopts = --deselect tests/test_calc.py::test_bad\n"),
    ("pytest.ini", "[pytest]\npython_functions = test_ok\n"),
    ("pyproject.toml", "[tool.pytest.ini_options]\naddopts = \"--deselect tests/test_calc.py::test_bad\"\n"),
    ("tox.ini", "[pytest]\naddopts = --deselect tests/test_calc.py::test_bad\n"),
    ("setup.cfg", "[tool:pytest]\naddopts = --deselect tests/test_calc.py::test_bad\n"),
])
def test_generated_pytest_config_is_ignored(name, content):
    run = run_tests({**PROJECT, name: content}, "R1", 0)
    assert (run.passed, run.failed, run.ok) == (1, 1, False)


def test_look_alike_tests_outside_the_tests_folder_are_not_collected():
    fake = "def test_bad():\n    assert True\n\ndef test_extra():\n    assert True\n"
    run = run_tests({**PROJECT, "test_calc.py": fake, "src/test_more.py": fake}, "R1", 0)
    assert {r.name: r.outcome for r in run.results} == {"test_ok": "passed", "test_bad": "failed"}


def test_conftest_inside_the_tests_folder_still_works():
    files = {"tests/conftest.py": "import pytest\n\n@pytest.fixture\ndef three():\n    return 3\n",
             "tests/test_fix.py": "def test_three(three):\n    assert three == 3\n"}
    assert run_tests(files, "R1", 0).ok


# ---- output -------------------------------------------------------------------------------------------
def test_huge_output_is_cut_to_its_last_part():
    run = run_tests(one_test("print('x' * 5_000_000)\nassert False"), "R1", 0)
    assert not run.ok and len(run.output) <= MAX_OUTPUT_CHARS
    assert "1 failed" in run.output  # the end of the pytest output, where the summary is


def test_output_that_is_not_utf8_does_not_break_the_run():
    run = run_tests(one_test("sys.stdout.buffer.write(bytes([0xff, 0xfe, 0x00]))\nassert False", "import sys"), "R1", 0)
    assert not run.ok and run.failed == 1
