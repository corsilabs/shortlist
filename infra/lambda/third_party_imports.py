"""Print the third-party modules a Lambda's handler module can import, as a JSON list.

Usage: python3 third_party_imports.py SRC_DIR MODULE [MODULE ...]

It follows every ``import`` and ``from ... import`` in ``shortlist`` modules reachable from
the given modules, including imports inside functions, and reports the top-level names that
are neither ``shortlist`` nor the standard library. infra/test/intake-stack.test.ts compares
the result with requirements.in, so a handler that starts importing a package the Lambda
does not ship fails CI instead of failing in AWS. It reads source only; nothing is imported.

Needs Python 3.12 or later, the version the source is written for.
"""

import ast
import json
import sys
from pathlib import Path


def module_file(src: Path, module: str) -> Path | None:
    base = src.joinpath(*module.split("."))
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    return None


def third_party_imports(src: Path, roots: list[str]) -> list[str]:
    seen: set[str] = set()
    found: set[str] = set()
    pending = list(roots)
    while pending:
        module = pending.pop()
        path = module_file(src, module)
        if module in seen or path is None:
            continue
        seen.add(module)
        parts = module.split(".")
        # Importing a module runs its packages' __init__ first.
        pending.extend(".".join(parts[:i]) for i in range(1, len(parts)))
        package = parts if path.name == "__init__.py" else parts[:-1]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    stem = package[: len(package) - node.level + 1]
                    base = ".".join(stem + ([node.module] if node.module else []))
                else:
                    base = node.module or ""
                names = [base] + [f"{base}.{alias.name}" for alias in node.names]
            for name in names:
                top = name.split(".")[0]
                if top == "shortlist":
                    pending.append(name)
                elif top and top not in sys.stdlib_module_names:
                    found.add(top)
    return sorted(found)


if __name__ == "__main__":
    print(json.dumps(third_party_imports(Path(sys.argv[1]), sys.argv[2:])))
