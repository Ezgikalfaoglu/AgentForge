"""Safe repairs of generated code and tests, and the one retry for files that stay broken.

Owner: Eda
Task: RK-01, RK-04 (live tuning from the official benchmark bench_quick, gpt-oss-120b)
The examples are shortened copies of real answers from that benchmark.
"""
import json

import pytest

from backend.agents.developer import DeveloperAgent
from backend.agents.qa import QAAgent
from backend.core.llm import LLMResponse
from backend.core.sandbox import run_tests
from backend.schemas.models import CodeBundle, Design, Requirements, SourceFile
from backend.services.code_repair import (absolute_imports, broken_files, repair_files, syntax_error,
                                          unescape_newlines)

# bench_quick R3 run 3: the first code version could not be imported
BANK = ('from .validation import validate_initial_balance, validate_amount\n\n\n'
        'class BankAccount:\n    def __init__(self, initial_balance=0):\n'
        '        validate_initial_balance(initial_balance)\n        self._balance = initial_balance\n\n'
        '    @property\n    def balance(self):\n        return self._balance\n')
VALIDATION = ('def validate_initial_balance(value):\n    if value < 0:\n'
              '        raise ValueError("Initial balance cannot be negative.")\n\n\n'
              'def validate_amount(amount):\n    if amount <= 0:\n        raise ValueError("bad amount")\n')
# bench_quick R2 run 2: the QA test file came back on one line, with the text \n
ESCAPED_TEST = ('import pytest\\nfrom password_checker import check_password, is_strong\\n\\n'
                'def test_us_1_1_check_password():\\n    assert check_password(\\"Abcdef1!\\") == []\\n')
# bench_quick R6 run 2: part of a code file with real line breaks, part with the text \n
HALF_ESCAPED = ('"""Word frequency."""\n\n\'\'\'notes\'\'\'\\n\\nimport re\\n\\n\\n'
                'def top_words(text, n):\\n    return re.findall(r"\\w+", text)[:n]\\n')


# ---- relative imports ------------------------------------------------------------------------------------
def test_real_relative_import_is_made_absolute_and_the_code_imports():
    files, notes = repair_files([SourceFile(path="bank_account.py", content=BANK),
                                 SourceFile(path="validation.py", content=VALIDATION)], fix_imports=True)
    assert files[0].content.startswith("from validation import validate_initial_balance, validate_amount")
    assert notes == ["bank_account.py: 1 relative import(s) changed to absolute "
                     "(files in the project root are top-level modules)"]
    test = "from bank_account import BankAccount\n\ndef test_balance():\n    assert BankAccount(5).balance == 5\n"
    run = run_tests({**{f.path: f.content for f in files}, "tests/test_bank.py": test}, "repair", 0, 60)
    assert run.ok, run.output[-800:]


def test_without_repair_the_same_code_fails_to_import():
    test = "from bank_account import BankAccount\n\ndef test_balance():\n    assert BankAccount(5).balance == 5\n"
    run = run_tests({"bank_account.py": BANK, "validation.py": VALIDATION, "tests/test_bank.py": test}, "raw", 0, 60)
    assert not run.ok and "relative import" in run.output


@pytest.mark.parametrize("line, expected", [
    ("from .validation import a, b", "from validation import a, b"),
    ("from ..validation import a", "from validation import a"),
    ("from . import parser", "import parser"),
    ("from . import parser, validation", "import parser, validation"),
    ("    from . import parser", "    import parser"),  # inside a function (bench_quick R10 run 3)
    ("from .validation.rules import a", "from validation.rules import a"),
])
def test_relative_import_forms(line, expected):
    new, n = absolute_imports(line + "\n", {"validation", "parser"})
    assert (new.rstrip("\n"), n) == (expected, 1)


@pytest.mark.parametrize("line", [
    "from .unknown import a",          # not a file of the project: left alone
    "from . import os",                # not a file of the project
    "from validation import a",        # already absolute
    "x = 'from .validation import a'",  # inside a string, not an import line
])
def test_other_lines_are_left_alone(line):
    assert absolute_imports(line + "\n", {"validation"}) == (line + "\n", 0)


def test_files_in_a_package_keep_their_relative_imports():
    files, notes = repair_files([SourceFile(path="pkg/a.py", content="from .b import x\n"),
                                 SourceFile(path="pkg/b.py", content="x = 1\n")], fix_imports=True)
    assert files[0].content == "from .b import x\n" and notes == []


def test_tests_are_not_import_rewritten():
    files, notes = repair_files([SourceFile(path="tests/test_a.py", content="from .x import y\n")], fix_imports=False)
    assert files[0].content == "from .x import y\n" and notes == []


# ---- text \n instead of line breaks ------------------------------------------------------------------------
def test_real_one_line_test_file_is_repaired():
    assert syntax_error(ESCAPED_TEST) is not None
    fixed = unescape_newlines(ESCAPED_TEST)
    assert syntax_error(fixed) is None
    assert 'assert check_password("Abcdef1!") == []' in fixed


def test_real_half_escaped_code_file_is_repaired():
    assert syntax_error(HALF_ESCAPED) is not None
    assert syntax_error(unescape_newlines(HALF_ESCAPED)) is None


def test_a_working_file_with_backslash_n_in_a_string_is_never_touched():
    good = 'TEXT = "a\\nb"\n\ndef f():\n    return TEXT\n'
    assert syntax_error(good) is None
    assert unescape_newlines(good) is None
    files, notes = repair_files([SourceFile(path="app.py", content=good)], fix_imports=True)
    assert files[0].content == good and notes == []


def test_a_broken_file_that_the_repair_cannot_fix_is_left_as_it_is():
    broken = "def f(:\\n    pass\\n"
    assert unescape_newlines(broken) is None
    assert list(broken_files([SourceFile(path="app.py", content=broken)])) == ["app.py"]


def test_non_python_files_are_left_alone():
    files, notes = repair_files([SourceFile(path="README.md", content="a\\nb")], fix_imports=True)
    assert files[0].content == "a\\nb" and notes == []


# ---- the agents ----------------------------------------------------------------------------------------------
class ScriptedLLM:
    name = "scripted"

    def __init__(self, answers):
        self.answers = list(answers)
        self.users = []

    def chat(self, agent, system, user):
        self.users.append(user)
        if not self.answers:
            raise AssertionError("unexpected extra call")
        return LLMResponse(text=self.answers.pop(0))


REQ = Requirements(summary="s", assumptions=[], stories=[
    {"id": "US-1", "story": "As a user ...", "acceptance_criteria": [{"id": "US-1.1", "text": "t"}]}])
DESIGN = Design(components=["bank"], interfaces=["BankAccount"], files=[
    {"path": "bank_account.py", "purpose": "account"}, {"path": "validation.py", "purpose": "checks"}])


def code_answer(bank=BANK, notes="built"):
    return json.dumps({"files": [{"path": "bank_account.py", "content": bank},
                                 {"path": "validation.py", "content": VALIDATION}], "notes": notes})


def test_developer_repairs_relative_imports_without_an_extra_call():
    llm = ScriptedLLM([code_answer()])
    agent = DeveloperAgent(llm)
    bundle = agent.run(REQ, DESIGN)
    assert len(llm.users) == 1
    assert bundle.files[0].content.startswith("from validation import")
    assert "Repairs: bank_account.py: 1 relative import(s)" in bundle.notes


def test_developer_asks_once_more_when_a_file_stays_broken():
    llm = ScriptedLLM([code_answer(bank="class BankAccount(:\n    pass\n"), code_answer()])
    agent = DeveloperAgent(llm)
    bundle = agent.run(REQ, DESIGN)
    assert len(llm.users) == 2
    assert "PREVIOUS ANSWER PROBLEMS" in llm.users[1] and "bank_account.py" in llm.users[1]
    assert syntax_error(bundle.files[0].content) is None
    assert "asked the model again because of syntax errors in: bank_account.py" in bundle.notes


def test_developer_asks_only_once():
    broken = code_answer(bank="class BankAccount(:\n    pass\n")
    llm = ScriptedLLM([broken, broken])
    bundle = DeveloperAgent(llm).run(REQ, DESIGN)
    assert len(llm.users) == 2 and syntax_error(bundle.files[0].content) is not None


def test_qa_repairs_the_real_one_line_test_file():
    answer = json.dumps({"files": [{"path": "tests/test_password_checker.py", "content": ESCAPED_TEST}],
                         "coverage": [{"test": "test_us_1_1_check_password", "criteria": ["US-1.1"]}],
                         "notes": "tests"})
    llm = ScriptedLLM([answer])
    tests = QAAgent(llm).write_tests(REQ, DESIGN, CodeBundle(files=[{"path": "a.py", "content": "x = 1\n"}]))
    assert len(llm.users) == 1
    assert syntax_error(tests.files[0].content) is None
    # before the repair this criterion was "untested", because the file could not be read
    assert [c.test for c in tests.coverage] == ["test_us_1_1_check_password"]
    assert "Repairs:" in tests.notes


def test_qa_asks_once_more_when_a_test_file_stays_broken():
    bad = json.dumps({"files": [{"path": "tests/test_a.py", "content": "def test_a(:\n    pass\n"}],
                      "coverage": [{"test": "test_a", "criteria": ["US-1.1"]}]})
    good = json.dumps({"files": [{"path": "tests/test_a.py", "content": "def test_a():\n    pass\n"}],
                       "coverage": [{"test": "test_a", "criteria": ["US-1.1"]}]})
    llm = ScriptedLLM([bad, good])
    tests = QAAgent(llm).write_tests(REQ, DESIGN, CodeBundle(files=[{"path": "a.py", "content": "x = 1\n"}]))
    assert len(llm.users) == 2 and "PREVIOUS ANSWER PROBLEMS" in llm.users[1]
    assert [c.test for c in tests.coverage] == ["test_a"]
