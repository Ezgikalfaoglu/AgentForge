"""Safe, mechanical repairs of generated files (RK-01, RK-04).  Owner: Eda.

Seen in the official live benchmark (bench_quick, gpt-oss-120b), team runs:
- 7 of 27 first code versions could not be imported because the Developer used relative imports
  between files in the project root ("from .validation import x"). pytest imports root files as
  top-level modules, so a relative import fails ("attempted relative import with no known parent").
- 2 answers held files (or parts of files) with the text "\\n" instead of real line breaks
  (one code answer, one test file). Such a file is not valid Python.

Both repairs change only how a file is written, never what it does, and are kept only when the
result is valid Python. Every repair is reported, so the user can see it in the agent's notes.
"""
from __future__ import annotations

import ast
import re

from ..schemas.models import SourceFile

_REL_FROM = re.compile(r"^(?P<indent>[ \t]*)from[ \t]+\.+(?P<module>[A-Za-z_][\w.]*)?[ \t]+import[ \t]+(?P<names>.+)$",
                       re.M)


def syntax_error(source: str) -> str | None:
    """None when the source is valid Python, else 'line N: message'."""
    try:
        ast.parse(source)
    except SyntaxError as exc:
        return f"line {exc.lineno}: {exc.msg}"
    return None


def unescape_newlines(source: str) -> str | None:
    """A file (or part of it) written with literal \\n: real line breaks back, only if the file is not
    valid Python now and that change makes it valid. A working file is never touched."""
    if "\\n" not in source or syntax_error(source) is None:
        return None
    fixed = (source.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
             .replace('\\"', '"').replace("\\'", "'"))
    return fixed if syntax_error(fixed) is None else None


def absolute_imports(source: str, root_modules: set[str]) -> tuple[str, int]:
    """'from .x import y' -> 'from x import y' and 'from . import x' -> 'import x', but only when x is
    a module in the project root. Returns the new source and how many lines changed."""
    changed = 0

    def repl(m: re.Match) -> str:
        nonlocal changed
        module, names = m.group("module"), m.group("names").strip()
        if module:
            if module.split(".")[0] not in root_modules:
                return m.group(0)
            changed += 1
            return f"{m.group('indent')}from {module} import {names}"
        imported = [n.strip() for n in names.strip("()").split(",") if n.strip()]
        if not imported or any(n.split(" as ")[0].strip() not in root_modules for n in imported):
            return m.group(0)
        changed += 1
        return f"{m.group('indent')}import {', '.join(imported)}"

    new = _REL_FROM.sub(repl, source)
    return (new, changed) if syntax_error(new) is None or syntax_error(source) is not None else (source, 0)


def repair_files(files: list[SourceFile], *, fix_imports: bool) -> tuple[list[SourceFile], list[str]]:
    """Applies the safe repairs. `fix_imports` only for code in the project root (the Developer)."""
    root_modules = {f.path[:-3] for f in files if f.path.endswith(".py") and "/" not in f.path}
    out, notes = [], []
    for f in files:
        content = f.content
        if f.path.endswith(".py"):
            unescaped = unescape_newlines(content)
            if unescaped is not None:
                content = unescaped
                notes.append(f"{f.path}: line breaks were written as text \\n; real line breaks restored")
            if fix_imports and "/" not in f.path:
                content, n = absolute_imports(content, root_modules)
                if n:
                    notes.append(f"{f.path}: {n} relative import(s) changed to absolute "
                                 "(files in the project root are top-level modules)")
        out.append(SourceFile(path=f.path, content=content))
    return out, notes


def broken_files(files: list[SourceFile]) -> dict[str, str]:
    """path -> syntax error, for every Python file that is still not valid."""
    return {f.path: err for f in files if f.path.endswith(".py") and (err := syntax_error(f.content))}
