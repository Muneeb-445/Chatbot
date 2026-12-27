"""Keep the layer boundaries documented in CLAUDE.md from eroding."""

import ast
from pathlib import Path

import pytest

import app

APP_DIR = Path(app.__file__).parent

# Layer -> import prefixes it must not use
FORBIDDEN = {
    "core": ["fastapi", "app.api", "app.services", "app.repositories", "app.db", "app.ai"],
    "db": ["fastapi", "app.api", "app.services", "app.repositories", "app.ai"],
    "repositories": ["fastapi", "app.api", "app.services", "app.ai", "app.integrations"],
    "integrations": ["fastapi", "app.api", "app.services", "app.repositories", "app.ai"],
    "ingestion": ["fastapi", "app.api", "app.services", "app.repositories", "app.ai"],
    "services": ["fastapi", "app.api", "app.schemas"],
    "ai": ["fastapi", "app.api", "app.repositories", "app.schemas"],
    "api/routers": ["app.repositories", "app.integrations", "app.ingestion", "app.ai"],
}


def _imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


@pytest.mark.parametrize("layer", FORBIDDEN)
def test_layer_does_not_import_forbidden_modules(layer: str):
    files = list((APP_DIR / layer).rglob("*.py"))
    assert files
    violations = [
        f"{path.relative_to(APP_DIR)} imports {name}"
        for path in files
        for name in _imports(path)
        for prefix in FORBIDDEN[layer]
        if name == prefix or name.startswith(prefix + ".")
    ]
    assert violations == []


def _async_functions(source: str) -> list[str]:
    return [n.name for n in ast.walk(ast.parse(source)) if isinstance(n, ast.AsyncFunctionDef)]


def test_routes_are_not_async():
    """Services are synchronous. Called from an async route, they block every other request."""
    files = [APP_DIR / "api" / "deps.py", *(APP_DIR / "api" / "routers").glob("*.py")]

    found = [name for path in files for name in _async_functions(path.read_text(encoding="utf-8"))]

    assert found == []
