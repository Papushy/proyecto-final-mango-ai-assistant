import logging
import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import application
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import (
    LATEST_VERSION,
    SCHEMAS_FOLDER,
    initialize_database,
)
from app.domain.data_model.training import RoutineDetail
from app.services.model.errors import RoutineNotFoundError


@pytest.mark.parametrize(
    "environ, expected",
    [
        ({}, "qwen3.5:4b"),
        ({"MANGO_OLLAMA_MODEL": ""}, "qwen3.5:4b"),
        ({"MANGO_OLLAMA_MODEL": "   "}, "qwen3.5:4b"),
        ({"MANGO_OLLAMA_MODEL": "otro:1b"}, "otro:1b"),
        ({"MANGO_OLLAMA_MODEL": "  otro:1b  "}, "otro:1b"),
        ({"MANGO_OLLAMA_MODEL": "cloud-coder:1b"}, "cloud-coder:1b"),
    ],
    ids=[
        "falta",
        "vacia",
        "solo_espacios",
        "con_valor",
        "con_espacios",
        "local_con_cloud",
    ],
)
def test_model_from_environment(environ, expected):
    assert application.model_from_environment(environ) == expected


def test_app_uses_local_ollama_and_ignores_environment_proxy(monkeypatch):
    created = []
    monkeypatch.setattr(
        application.ollama,
        "Client",
        lambda **kwargs: created.append(kwargs) or object(),
    )
    monkeypatch.delenv("MANGO_OLLAMA_HOST", raising=False)
    monkeypatch.setenv("OLLAMA_HOST", "http://otra-maquina:11434")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:8080")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.invalid:8080")
    monkeypatch.setenv("MANGO_OLLAMA_MODEL", "otro:1b")

    app = application.create_app()

    assert created == [{"host": "http://127.0.0.1:11434", "trust_env": False, "timeout": 180}]
    assert app.state.chat_model.model == "otro:1b"


@pytest.mark.parametrize(
    "value, expected",
    [
        ("", "http://127.0.0.1:11434"),
        ("   ", "http://127.0.0.1:11434"),
        ("http://localhost:11434", "http://localhost:11434"),
        ("http://[::1]:11434", "http://[::1]:11434"),
        (" http://host.docker.internal:11434 ", "http://host.docker.internal:11434"),
    ],
)
def test_ollama_host_from_environment(value, expected):
    environ = {"MANGO_OLLAMA_HOST": value}

    assert application.ollama_host_from_environment(environ) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://otra-maquina:11434",
        "http://192.168.1.10:11434",
        "https://ollama.com:443",
        "http://127.0.0.1.example.com:11434",
        "http://localhost@example.com:11434",
        "http://localhost:11434@example.com",
        "http://localhost:11434/api",
        "http://localhost",
        "localhost:11434",
    ],
)
def test_create_app_refuses_remote_ollama(monkeypatch, value):
    monkeypatch.delenv("MANGO_OLLAMA_MODEL", raising=False)
    monkeypatch.setenv("MANGO_OLLAMA_HOST", value)

    with pytest.raises(ValueError) as raised:
        application.create_app()

    assert "MANGO_OLLAMA_HOST" in str(raised.value)


@pytest.mark.parametrize(
    "value",
    [
        "gemma4:cloud",
        "gpt-oss:120b-cloud",
        "GEMMA4:CLOUD",
        "gpt-oss:120b-Cloud",
        "  gemma4:cloud  ",
    ],
    ids=["dos_puntos", "guion", "mayusculas", "mixtas", "con_espacios"],
)
def test_model_from_environment_rejects_cloud_models(value):
    with pytest.raises(ValueError) as raised:
        application.model_from_environment({"MANGO_OLLAMA_MODEL": value})

    assert "MANGO_OLLAMA_MODEL" in str(raised.value)
    assert value.strip() in str(raised.value)


def test_create_app_refuses_cloud_model(monkeypatch):
    monkeypatch.setenv("MANGO_OLLAMA_MODEL", "gemma4:cloud")

    with pytest.raises(ValueError) as raised:
        application.create_app()

    assert "MANGO_OLLAMA_MODEL" in str(raised.value)
    assert "gemma4:cloud" in str(raised.value)


def test_injected_model_skips_cloud_check(monkeypatch):
    monkeypatch.setenv("MANGO_OLLAMA_MODEL", "gemma4:cloud")
    chat_model = object()

    app = application.create_app(chat_model=chat_model)

    assert app.state.chat_model is chat_model


def test_startup_creates_database_with_catalog(tmp_path):
    database_path = tmp_path / "mango.db"
    app = application.create_app(chat_model=object(), database_path=database_path)
    with TestClient(app):
        pass
    connection = sqlite3.connect(database_path)
    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM catalogo_ejercicios"
        ).fetchone()[0]
        version = connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()
    assert count == 658
    assert version == LATEST_VERSION


def test_startup_upgrades_legacy_database(tmp_path):
    database_path = tmp_path / "mango.db"
    connection = sqlite3.connect(database_path)
    try:
        connection.executescript(
            (SCHEMAS_FOLDER / "rutinas/001_create_routines.sql").read_text(encoding="utf-8")
            + (SCHEMAS_FOLDER / "ejercicios/002_create_exercises.sql").read_text(encoding="utf-8")
            + """
            INSERT INTO rutinas (id, dia, nombre) VALUES (1, 'martes', 'Espalda');
            INSERT INTO ejercicios (id, rutina_id, nombre, series, repeticiones, orden)
            VALUES (1, 1, 'Remo', 4, 8, 1);
            """
        )
        connection.commit()
    finally:
        connection.close()
    app = application.create_app(chat_model=object(), database_path=database_path)
    with TestClient(app):
        pass
    connection = sqlite3.connect(database_path)
    try:
        routine = connection.execute(
            "SELECT nombre FROM rutinas WHERE id = 1"
        ).fetchone()
        catalog_count = connection.execute(
            "SELECT COUNT(*) FROM catalogo_ejercicios"
        ).fetchone()[0]
    finally:
        connection.close()
    assert routine == ("Espalda",)
    assert catalog_count >= 60


def test_create_app_does_not_touch_database(tmp_path):
    database_path = tmp_path / "mango.db"
    application.create_app(chat_model=object(), database_path=database_path)
    assert not database_path.exists()


def test_startup_fails_on_unknown_database(tmp_path):
    database_path = tmp_path / "mango.db"
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("CREATE TABLE desconocida (id INTEGER)")
        connection.commit()
    finally:
        connection.close()
    app = application.create_app(chat_model=object(), database_path=database_path)
    with pytest.raises(sqlite3.DatabaseError):
        with TestClient(app):
            pass


def test_create_app_wires_reader_and_clock(tmp_path):
    database_path = tmp_path / "mango.db"

    def clock():
        return date(2026, 12, 14)

    app = application.create_app(
        chat_model=object(), database_path=database_path, today=clock
    )
    default = application.create_app(chat_model=object())

    assert app.state.today is clock
    assert default.state.today == date.today
    reader = app.state.training_reader
    assert isinstance(reader, SqliteTrainingReader)
    # Lee de la ruta recibida.
    with pytest.raises(sqlite3.OperationalError):
        reader.get_routine_for_weekday("lunes")
    initialize_database(database_path)
    assert reader.get_routine_for_weekday("lunes") is None


def test_create_app_wires_writer(tmp_path):
    database_path = tmp_path / "mango.db"
    app = application.create_app(chat_model=object(), database_path=database_path)

    writer = app.state.training_writer

    assert isinstance(writer, SqliteTrainingWriter)
    # Escribe en la ruta recibida y no crea la base.
    with pytest.raises(sqlite3.OperationalError):
        writer.delete_routine("lunes")
    assert not database_path.exists()
    initialize_database(database_path)
    with pytest.raises(RoutineNotFoundError):
        writer.delete_routine("lunes")
    writer.save_routine(RoutineDetail("lunes", "Empuje", ()), replace=False)
    assert app.state.training_reader.get_routine_for_weekday("lunes") == RoutineDetail(
        "lunes", "Empuje", ()
    )


@pytest.fixture
def restored_loggers():
    root = logging.getLogger()
    app_logger = logging.getLogger("app")
    saved = (
        root.level,
        list(root.handlers),
        app_logger.level,
        list(app_logger.handlers),
    )
    yield app_logger
    root.setLevel(saved[0])
    root.handlers[:] = saved[1]
    app_logger.setLevel(saved[2])
    app_logger.handlers[:] = saved[3]


def test_create_app_configures_only_the_app_logger(restored_loggers):
    root = logging.getLogger()
    httpx_logger = logging.getLogger("httpx")
    httpx_level = httpx_logger.level
    httpx_handlers = list(httpx_logger.handlers)
    restored_loggers.handlers.clear()
    root_state = (root.level, list(root.handlers))

    application.create_app(chat_model=object())
    application.create_app(chat_model=object())

    assert restored_loggers.level == logging.INFO
    assert len(restored_loggers.handlers) == 1
    assert isinstance(restored_loggers.handlers[0], logging.StreamHandler)
    assert (root.level, root.handlers) == root_state
    assert (httpx_logger.level, httpx_logger.handlers) == (httpx_level, httpx_handlers)


def test_create_app_respects_a_handler_already_on_the_app_logger(restored_loggers):
    own = logging.NullHandler()
    restored_loggers.handlers[:] = [own]

    application.create_app(chat_model=object())

    assert restored_loggers.handlers == [own]


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:1420",
        "https://tauri.localhost",
        "http://192.168.1.10:1420",
        "http://10.0.2.2:1420",
        "tauri://localhost",
    ],
)
def test_cors_allows_tauri_and_lan_origins(tmp_path, origin):
    app = application.create_app(
        chat_model=object(), database_path=tmp_path / "mango.db"
    )
    with TestClient(app) as client:
        preflight = client.options(
            "/routines",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )
        listed = client.get("/routines", headers={"Origin": origin})

    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    assert listed.headers["access-control-allow-origin"] == origin


def test_cors_rejects_unrelated_origin(tmp_path):
    app = application.create_app(
        chat_model=object(), database_path=tmp_path / "mango.db"
    )
    origin = "https://evil.example"
    with TestClient(app) as client:
        preflight = client.options(
            "/routines",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )

    assert preflight.headers.get("access-control-allow-origin") != origin
