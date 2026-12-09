# R10 · Calculator without eval

File: `calculator.py` in the project root.

- `calculate(expression: str) -> float`: the value of the expression.

Supported: whole and decimal numbers, `+ - * /`, parentheses, spaces anywhere, and a minus sign directly in
front of a number or an opening parenthesis (`-2 + 3`, `-(1 + 2)`). `*` and `/` bind stronger than `+` and `-`;
operators of the same strength work from left to right.

Errors: `ZeroDivisionError` for division by zero; `ValueError` for anything that is not a valid expression
(empty text, unknown characters, unbalanced parentheses, two operators in a row such as `2 + * 3`).

The code must not use `eval`, `exec`, `compile` or any other way of running the text as Python.
