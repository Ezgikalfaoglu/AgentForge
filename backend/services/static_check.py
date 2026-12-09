"""Static safety check of generated code (RK-05).  Owner: Eda.

The generated code is read with `ast`, never imported or run here. It looks for:
- dangerous built-ins called by name: eval, exec, compile, __import__
- process calls: os.system, os.popen, os.exec*, os.spawn*, os.fork, and any use of subprocess
- network access: socket and the usual network libraries (requests, httpx, urllib.request, ...)

Import aliases are followed (`import os as o; o.system(...)`, `from os import system`).
To avoid false alarms, a method on some other object is not a finding: `model.eval()`,
`re.compile(...)` and `from http import HTTPStatus` are fine.

The findings are input for the Reviewer and are written into the Developer notes, so they are
visible in the event stream. A finding is a warning to look at, not proof of harm.
"""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass, field

from ..schemas.models import SourceFile

DANGEROUS_BUILTINS = {"eval", "exec", "compile", "__import__"}
PROCESS_MODULES = {"subprocess", "pty", "multiprocessing"}
OS_PROCESS_CALLS = {"system", "popen", "fork", "forkpty", "kill", "killpg"}
OS_PROCESS_PREFIXES = ("exec", "spawn", "posix_spawn")
NETWORK_MODULES = {
    "socket", "socketserver", "ssl", "requests", "httpx", "aiohttp", "urllib3", "urllib.request",
    "http.client", "http.server", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "xmlrpc",
    "websocket", "websockets", "paramiko", "asyncssh",
}


@dataclass
class Finding:
    file: str
    line: int
    kind: str  # dangerous_call | process | network | unparsable
    name: str
    message: str


@dataclass
class StaticCheckReport:
    findings: list[Finding] = field(default_factory=list)
    checked_files: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_review_input(self) -> list[dict]:
        """Plain dicts, ready to go into the Reviewer's payload."""
        return [asdict(f) for f in self.findings]

    def summary(self) -> str:
        if not self.findings:
            return ""
        shown = "; ".join(f"{f.file}:{f.line} {f.name} ({f.kind})" for f in self.findings[:10])
        more = f"; and {len(self.findings) - 10} more" if len(self.findings) > 10 else ""
        return f"{len(self.findings)} finding(s): {shown}{more}."


def _module_kind(module: str) -> str | None:
    """'network' / 'process' when the module or one of its parents is on a list, else None."""
    parts = module.split(".")
    for i in range(len(parts), 0, -1):
        name = ".".join(parts[:i])
        if name in NETWORK_MODULES:
            return "network"
        if name in PROCESS_MODULES:
            return "process"
    return None


def _is_os_process_call(attr: str) -> bool:
    return attr in OS_PROCESS_CALLS or attr.startswith(OS_PROCESS_PREFIXES)


def _dotted(node: ast.AST) -> str | None:
    """'a.b.c' for a Name/Attribute chain, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


class _Visitor(ast.NodeVisitor):
    def __init__(self, path: str, defined: set[str] | None = None):
        self.path = path
        self.defined = defined or set()  # functions the file defines itself, e.g. its own eval()
        self.findings: list[Finding] = []
        self.aliases: dict[str, str] = {}  # local name -> full dotted name it stands for
        self.flagged_locals: set[str] = set()  # names whose import was already reported

    def add(self, node: ast.AST, kind: str, name: str, message: str) -> None:
        self.findings.append(Finding(self.path, getattr(node, "lineno", 0), kind, name, message))

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            local = alias.asname or alias.name.split(".")[0]
            self.aliases[local] = alias.name if alias.asname else alias.name.split(".")[0]
            kind = _module_kind(alias.name)
            if kind:
                self.add(node, kind, alias.name, f"imports {alias.name}")
                self.flagged_locals.add(local)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        for alias in node.names:
            full = f"{module}.{alias.name}" if module else alias.name
            local = alias.asname or alias.name
            self.aliases[local] = full
            kind = _module_kind(module) or _module_kind(full)
            if not kind and module == "os" and _is_os_process_call(alias.name):
                kind = "process"
            elif not kind and module == "builtins" and alias.name in DANGEROUS_BUILTINS:
                kind = "dangerous_call"
            if kind:
                self.add(node, kind, full, f"imports {full}")
                self.flagged_locals.add(local)
        self.generic_visit(node)

    def _resolve(self, dotted: str) -> str:
        head, _, rest = dotted.partition(".")
        base = self.aliases.get(head, head)
        return f"{base}.{rest}" if rest else base

    def visit_Call(self, node: ast.Call) -> None:
        dotted = _dotted(node.func)
        if dotted and dotted.split(".")[0] not in self.flagged_locals:
            local_head = dotted.split(".")[0]
            full = self._resolve(dotted)
            if "." not in dotted and dotted in DANGEROUS_BUILTINS \
                    and local_head not in self.aliases and dotted not in self.defined:
                self.add(node, "dangerous_call", dotted, f"calls {dotted}()")
            elif full in {f"builtins.{b}" for b in DANGEROUS_BUILTINS}:
                self.add(node, "dangerous_call", full, f"calls {full}()")
            elif full.startswith("os.") and _is_os_process_call(full.split(".")[1]):
                self.add(node, "process", full, f"calls {full}()")
            elif "." in full and (kind := _module_kind(full.rsplit(".", 1)[0])):
                # e.g. `import urllib` and then urllib.request.urlopen(...): the import alone was harmless
                if local_head in self.aliases:
                    self.add(node, kind, full, f"calls {full}()")
        self.generic_visit(node)


def check_source(path: str, source: str) -> list[Finding]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Finding(path, exc.lineno or 0, "unparsable", "SyntaxError",
                        "the file could not be parsed, so it was not checked")]
    defined = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    visitor = _Visitor(path, defined)
    visitor.visit(tree)
    return visitor.findings


def check_files(files: list[SourceFile]) -> StaticCheckReport:
    report = StaticCheckReport()
    for f in files:
        report.checked_files.append(f.path)
        if f.path.endswith(".py"):
            report.findings += check_source(f.path, f.content)
    return report
