from __future__ import annotations

import ast
from typing import Tuple


FORBIDDEN_MODULES = {
    "subprocess",
    "os",
    "shutil",
    "socket",
    "ctypes",
    "importlib",
    "multiprocessing",
    "pty",
    "resource",
    "sys",
    "pathlib",
    "urllib",
    "http",
    "requests",
    "httpx",
}

FORBIDDEN_CALLS = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "breakpoint",
    "input",
}

FORBIDDEN_ATTRIBUTES = {
    "__subclasses__",
    "__globals__",
    "__builtins__",
    "__code__",
    "__closure__",
}


class ScriptValidationError(ValueError):
    pass


def validate_playwright_script(source: str) -> Tuple[bool, str]:
    """
    Validate user-submitted Python Playwright test scripts via AST inspection.
    Scripts must define `def run_test(page, base_url):` (or `async def run_test`)
    and may not import OS/network/subprocess modules or call dangerous builtins.
    """
    if not source or not source.strip():
        raise ScriptValidationError("Test script cannot be empty.")

    if len(source) > 100_000:
        raise ScriptValidationError("Test script exceeds maximum allowed size (100 KB).")

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ScriptValidationError(f"Python syntax error at line {exc.lineno}: {exc.msg}") from exc

    has_run_test = False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in FORBIDDEN_MODULES:
                    raise ScriptValidationError(f"Import of restricted module '{alias.name}' is not allowed.")

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_mod = node.module.split(".")[0]
                if root_mod in FORBIDDEN_MODULES:
                    raise ScriptValidationError(f"Import from restricted module '{node.module}' is not allowed.")

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                raise ScriptValidationError(f"Call to restricted builtin '{node.func.id}()' is not allowed.")

        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRIBUTES:
                raise ScriptValidationError(f"Access to restricted attribute '{node.attr}' is not allowed.")

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == "run_test":
                has_run_test = True

    if not has_run_test:
        raise ScriptValidationError(
            "Script must define a `def run_test(page, base_url):` entrypoint function."
        )

    return True, "Valid Playwright test script."
