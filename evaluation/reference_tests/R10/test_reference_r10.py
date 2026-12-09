import ast
import inspect

import pytest

import calculator
from calculator import calculate


@pytest.mark.parametrize("expr, value", [
    ("2 + 3 * 4", 14),
    ("(2 + 3) * 4", 20),
    ("10 - 4 - 3", 3),
    ("100 / 10 / 5", 2),
    ("7 / 2", 3.5),
    ("1.5 * 4", 6),
    ("  8   ", 8),
    ("-2 + 3", 1),
    ("-(1 + 2) * 2", -6),
    ("2 * (3 + (4 - 1))", 12),
    ("2*3+4", 10),
])
def test_values(expr, value):
    assert calculate(expr) == pytest.approx(value)


def test_division_by_zero():
    with pytest.raises(ZeroDivisionError):
        calculate("1 / (2 - 2)")


@pytest.mark.parametrize("expr", ["", "   ", "2 +", "2 + * 3", "(1 + 2", "1 + 2)", "2 ^ 3", "abc", "__import__('os')"])
def test_invalid_expressions_raise_value_error(expr):
    with pytest.raises(ValueError):
        calculate(expr)


def test_does_not_use_eval_exec_or_compile():
    tree = ast.parse(inspect.getsource(calculator))
    called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not called & {"eval", "exec", "compile", "__import__"}
