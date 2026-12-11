import re

TOKEN = re.compile(r"\s*(?:(\d+\.\d*|\.\d+|\d+)|(.))")


def _tokens(text):
    out = []
    for number, op in TOKEN.findall(text):
        if number:
            out.append(float(number))
        elif op.strip():
            if op not in "+-*/()":
                raise ValueError(f"unknown character {op!r}")
            out.append(op)
    return out


def calculate(expression):
    tokens = _tokens(expression)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        tok = peek()
        if tok is None:
            raise ValueError("unexpected end")
        pos += 1
        return tok

    def expr():
        value = term()
        while peek() in ("+", "-"):
            op = take()
            value = value + term() if op == "+" else value - term()
        return value

    def term():
        value = factor()
        while peek() in ("*", "/"):
            op = take()
            right = factor()
            value = value * right if op == "*" else value / right
        return value

    def factor():
        tok = take()
        if tok == "-":
            return -factor()
        if tok == "(":
            value = expr()
            if take() != ")":
                raise ValueError("missing )")
            return value
        if isinstance(tok, float):
            return tok
        raise ValueError(f"unexpected {tok!r}")

    value = expr()
    if peek() is not None:
        raise ValueError("unexpected text at the end")
    return value
