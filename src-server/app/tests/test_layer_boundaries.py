import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
# Lo que cada capa no puede importar.
FORBIDDEN = {
    "domain": (
        "app.api", "app.services", "app.database", "app.llm", "app.telemetry",
        "fastapi", "pydantic", "ollama", "sqlite3", "posthog",
    ),
    "services": (
        "app.api", "app.database", "app.llm", "app.telemetry",
        "fastapi", "ollama", "sqlite3", "posthog",
    ),
    "api": (
        "app.domain", "app.database", "app.llm", "app.telemetry",
        "ollama", "sqlite3", "posthog",
    ),
    "database": ("app.api", "app.telemetry", "fastapi", "ollama", "posthog"),
    "llm": ("app.api", "app.database", "app.telemetry", "fastapi", "sqlite3", "posthog"),
    "telemetry": ("app.api", "app.database", "app.llm", "fastapi", "ollama", "sqlite3"),
}


def _imports(path: Path) -> list[str]:
    names = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, path
            names += [f"{node.module}.{a.name}" for a in node.names]
    return names


@pytest.mark.parametrize("layer", FORBIDDEN)
def test_layer_only_imports_what_it_may(layer):
    folder = APP / layer
    modules = [
        path
        for path in folder.rglob("*.py")
        if "tests" not in path.relative_to(folder).parts
    ]
    assert modules

    for path in modules:
        for name in _imports(path):
            assert not any(
                name == bad or name.startswith(f"{bad}.")
                for bad in FORBIDDEN[layer]
            ), f"{path.relative_to(APP)} importa {name}"
