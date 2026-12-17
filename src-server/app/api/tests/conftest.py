import inspect
import os

import pytest

from app import application
from app.database.sqlite.initialize import initialize_database


class _RealDatabaseForbidden(os.PathLike):
    """Ruta por defecto de `create_app` durante los tests: no se puede usar."""

    def _fail(self):
        raise AssertionError(
            "Un test creó la app sin `database_path`: usaría la base real "
            "mango.db. Pasa la ruta del fixture `database_path`, definido en "
            "app/api/tests/conftest.py."
        )

    def __fspath__(self):
        self._fail()

    def __getattr__(self, name):
        self._fail()


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return path


@pytest.fixture(autouse=True)
def forbid_default_database(monkeypatch):
    parameters = inspect.signature(application.create_app).parameters
    parameter = parameters.get("database_path")
    if parameter is None or parameter.default is inspect.Parameter.empty:
        pytest.fail(
            "`create_app` ya no tiene un parámetro `database_path` con valor "
            "por defecto: actualiza la protección de app/api/tests/conftest.py."
        )
    forbidden = _RealDatabaseForbidden()
    create_app = application.create_app
    positional = [
        name
        for name, item in parameters.items()
        if item.kind
        in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if "database_path" in positional:
        defaults = list(create_app.__defaults__ or ())
        offset = len(positional) - len(defaults)
        defaults[positional.index("database_path") - offset] = forbidden
        monkeypatch.setattr(create_app, "__defaults__", tuple(defaults))
    else:
        kwdefaults = dict(create_app.__kwdefaults__ or {})
        kwdefaults["database_path"] = forbidden
        monkeypatch.setattr(create_app, "__kwdefaults__", kwdefaults)


@pytest.fixture
def detects_intent():
    """Los tests que lo piden pasan por la detección de intención."""


@pytest.fixture(autouse=True)
def without_intent_detection(request, monkeypatch):
    # Los dobles responden solo a la conversación; la detección va aparte.
    if "detects_intent" not in request.fixturenames:
        monkeypatch.setattr("app.services.chat.reply.detect_flow", lambda *_: None)

