"""
Check Python imports against the project's allowed layer dependencies.

Usage: python tools/check_layers.py <path-to-source-package>
Example: python tools/check_layers.py src

Exit code 0 means no violations; exit code 1 means violations were found.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path


ALLOWED = {
    "views": {"viewmodels"},
    "viewmodels": {"data", "services"},
    "data": set(),
    "services": set(),
    "security": set(),
}


def module_name(file: Path, root: Path) -> str:
    parts = list(file.relative_to(root.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def resolve(node: ast.ImportFrom, current: str, is_package: bool) -> str:
    """Resolve a relative import to a dotted module name."""
    if node.level == 0:
        return node.module or ""

    base = current.split(".")
    if not is_package:
        base = base[:-1]
    remove_count = node.level - 1
    if remove_count > len(base):
        return ""
    base = base[: len(base) - remove_count]
    if node.module:
        base.extend(node.module.split("."))
    return ".".join(base)


def imported_modules(file: Path, current: str) -> list[tuple[int, str]]:
    tree = ast.parse(file.read_text(encoding="utf-8-sig"), filename=str(file))
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            target = resolve(node, current, file.name == "__init__.py")
            if node.module is None:
                found.extend(
                    (node.lineno, f"{target}.{alias.name}".strip("."))
                    for alias in node.names
                )
            else:
                found.append((node.lineno, target))
    return found


def layer_of(module: str, package: str) -> str | None:
    parts = module.split(".")
    if parts and parts[0] == package:
        parts = parts[1:]
    return parts[0] if parts and parts[0] in ALLOWED else None


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2

    root = Path(argv[1]).resolve()
    if not root.is_dir():
        print(f"ERROR: source package directory does not exist: {root}")
        return 2

    package = root.name
    files = sorted(root.rglob("*.py"))
    if not files:
        print(f"ERROR: no Python files found in {root}")
        return 2

    violations: list[str] = []
    for file in files:
        current = module_name(file, root)
        source_layer = layer_of(current, package)
        if source_layer is None:
            continue
        for line, target in imported_modules(file, current):
            target_layer = layer_of(target, package)
            if (
                target_layer is not None
                and target_layer != source_layer
                and target_layer not in ALLOWED[source_layer]
            ):
                violations.append(
                    f"{file.relative_to(root.parent)}:{line}  "
                    f"{source_layer} -> {target_layer}  ({target})"
                )

    print(f"Scanned {len(files)} file(s) in package '{package}'.")
    if violations:
        print(f"FAILED: {len(violations)} layer violation(s)")
        for item in violations:
            print(f"  {item}")
        return 1

    print("PASSED: all imports follow the allowed layer dependencies.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
