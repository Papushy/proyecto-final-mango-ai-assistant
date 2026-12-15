import os

import pytest

from app import application


class _RealDatabaseForbidden(os.PathLike):
    """Ruta por defecto de `create_app` durante los tests: no se puede usar."""

    def _fail(self):
        raise AssertionError(
            "Un test creó la app sin `database_path`: usaría la base real "
            "mango.db. Pasa la ruta del fixture `database_path`."
        )

    def __fspath__(self):
        self._fail()

    def __getattr__(self, name):
        self._fail()


@pytest.fixture(autouse=True)
def forbid_default_database(monkeypatch):
    defaults = list(application.create_app.__defaults__)
    names = application.create_app.__code__.co_varnames[: len(defaults)]
    defaults[names.index("database_path")] = _RealDatabaseForbidden()
    monkeypatch.setattr(application.create_app, "__defaults__", tuple(defaults))
