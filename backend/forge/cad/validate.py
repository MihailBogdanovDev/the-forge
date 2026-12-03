"""Static validation of LLM-written build123d scripts (spec 5.4). Runs before any execution."""
from __future__ import annotations

import ast

ALLOWED_IMPORTS = {"build123d", "math"}
DENIED_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "getattr",
    "setattr", "delattr", "input", "breakpoint", "os", "sys", "subprocess", "socket", "shutil",
    "pathlib", "importlib",
}


def validate_script(src: str) -> list[str]:
    """Return a list of problems; an empty list means the script may be run."""
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return [f"Syntax error on line {exc.lineno}: {exc.msg}"]

    errors: list[str] = []

    def err(node: ast.AST, msg: str) -> None:
        errors.append(f"line {getattr(node, 'lineno', '?')}: {msg}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS or "." in alias.name and alias.name.split(".")[0] != "build123d":
                    err(node, f"import of '{alias.name}' is not allowed (only build123d and math)")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if node.level or root not in ALLOWED_IMPORTS:
                err(node, f"import from '{'.' * node.level}{node.module or ''}' is not allowed (only build123d and math)")
        elif isinstance(node, ast.Name):
            if node.id in DENIED_NAMES:
                err(node, f"use of '{node.id}' is not allowed")
            elif node.id.startswith("__"):
                err(node, f"use of dunder name '{node.id}' is not allowed")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                err(node, f"access to attribute '{node.attr}' is not allowed")
            elif node.attr in DENIED_NAMES:
                err(node, f"access to attribute '{node.attr}' is not allowed")

    has_build = any(isinstance(n, ast.FunctionDef) and n.name == "build" for n in tree.body)
    if not has_build:
        errors.append("script must define a top-level function 'def build()' returning the part")
    return errors
