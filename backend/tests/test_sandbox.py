import pytest

from backend.core.sandbox import UnsafePathError, run_tests

CODE = "def add(a, b):\n    return a + b\n"
TEST = "from calc import add\n\ndef test_ok():\n    assert add(1, 2) == 3\n\ndef test_bad():\n    assert add(1, 1) == 3\n"


def test_counts_and_per_test_results():
    run = run_tests({"calc.py": CODE, "tests/test_calc.py": TEST}, "R1", 0, timeout_s=60)
    assert (run.passed, run.failed, run.ok) == (1, 1, False)
    assert {r.name: r.outcome for r in run.results} == {"test_ok": "passed", "test_bad": "failed"}


def test_import_error_is_an_error_not_a_pass():
    run = run_tests({"tests/test_x.py": "import missing_module\n\ndef test_a():\n    pass\n"}, "R1", 0)
    assert not run.ok and run.errors >= 1


@pytest.mark.parametrize("path", ["../evil.py", "/etc/passwd", "C:/x.py", ""])
def test_unsafe_paths_are_refused(path):
    with pytest.raises(UnsafePathError):
        run_tests({path: "x = 1"}, "R1", 0)


def test_secrets_are_not_passed_to_generated_code(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "secret-value")
    test = "import os\n\ndef test_no_key():\n    assert 'LLM_API_KEY' not in os.environ\n"
    assert run_tests({"tests/test_env.py": test}, "R1", 0).ok
