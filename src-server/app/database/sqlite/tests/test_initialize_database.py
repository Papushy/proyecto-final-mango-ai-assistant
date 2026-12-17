import importlib
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

from app.database.sqlite import initialize
from app.database.sqlite.initialize import (
    LATEST_VERSION,
    SCHEMA_FILES,
    SCHEMAS_FOLDER,
    initialize_database,
)

ALL_TABLES = sorted(
    [
        "catalogo_articulaciones",
        "catalogo_ejercicios",
        "catalogo_grupos_secundarios",
        "ejercicios",
        "rutinas",
    ]
)


def tables(path):
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    finally:
        connection.close()
    return sorted(r[0] for r in rows)


def test_creates_database_if_missing(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    assert path.exists()
    assert tables(path) == ALL_TABLES
    connection = sqlite3.connect(path)
    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM catalogo_ejercicios"
        ).fetchone()[0]
        version = connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()
    assert count == 658
    assert version == LATEST_VERSION


def test_rejects_file_that_is_not_a_database(tmp_path):
    path = tmp_path / "mango.db"
    path.write_bytes(b"contenido previo")
    with pytest.raises(sqlite3.DatabaseError):
        initialize_database(path)
    assert path.read_bytes() == b"contenido previo"


def test_upgrades_legacy_database_keeping_routines(tmp_path):
    path = tmp_path / "mango.db"
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            (SCHEMAS_FOLDER / "rutinas/001_create_routines.sql").read_text(encoding="utf-8")
            + (SCHEMAS_FOLDER / "ejercicios/002_create_exercises.sql").read_text(encoding="utf-8")
            + """
            INSERT INTO rutinas (id, dia, nombre) VALUES (1, 'lunes', 'Pecho');
            INSERT INTO ejercicios (id, rutina_id, nombre, series, repeticiones, orden)
            VALUES (1, 1, 'Flexiones', 3, 10, 1);
            """
        )
        connection.commit()
    finally:
        connection.close()
    initialize_database(path)
    connection = sqlite3.connect(path)
    try:
        routine = connection.execute(
            "SELECT dia, nombre FROM rutinas WHERE id = 1"
        ).fetchone()
        exercise = connection.execute(
            "SELECT nombre, series, repeticiones FROM ejercicios WHERE id = 1"
        ).fetchone()
        catalog_count = connection.execute(
            "SELECT COUNT(*) FROM catalogo_ejercicios"
        ).fetchone()[0]
        version = connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()
    assert routine == ("lunes", "Pecho")
    assert exercise == ("Flexiones", 3, 10)
    assert catalog_count == 658
    assert version == LATEST_VERSION


def test_up_to_date_database_is_not_modified(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    before = path.read_bytes()
    mtime = path.stat().st_mtime_ns
    initialize_database(path)
    assert path.read_bytes() == before
    assert path.stat().st_mtime_ns == mtime


def test_empty_database_receives_all_schemas(tmp_path):
    path = tmp_path / "mango.db"
    sqlite3.connect(path).close()
    initialize_database(path)
    assert tables(path) == ALL_TABLES


def test_failed_upgrade_leaves_database_unchanged(tmp_path, monkeypatch):
    schemas = tmp_path / "schemas"
    shutil.copytree(SCHEMAS_FOLDER, schemas)
    (schemas / "catalogo_ejercicios/004_load_exercise_catalog.sql").write_text(
        "INSERT INTO tabla_inexistente VALUES (1);",
        encoding="utf-8",
    )
    monkeypatch.setattr(initialize, "SCHEMAS_FOLDER", schemas)
    path = tmp_path / "mango.db"
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            (schemas / "rutinas/001_create_routines.sql").read_text(encoding="utf-8")
            + (schemas / "ejercicios/002_create_exercises.sql").read_text(encoding="utf-8")
        )
        connection.commit()
    finally:
        connection.close()
    before = path.read_bytes()
    with pytest.raises(sqlite3.Error):
        initialize_database(path)
    assert path.read_bytes() == before
    connection = sqlite3.connect(path)
    try:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='catalogo_ejercicios'"
        ).fetchone() is None
    finally:
        connection.close()
    assert version == 0


def test_rejects_newer_schema_version(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    connection = sqlite3.connect(path)
    try:
        connection.execute(f"PRAGMA user_version = {LATEST_VERSION + 1}")
        connection.commit()
    finally:
        connection.close()
    before = path.read_bytes()
    with pytest.raises(sqlite3.DatabaseError) as raised:
        initialize_database(path)
    assert str(LATEST_VERSION + 1) in str(raised.value)
    assert str(LATEST_VERSION) in str(raised.value)
    assert path.read_bytes() == before


def test_rejects_unknown_unversioned_database(tmp_path):
    path = tmp_path / "mango.db"
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE otra (id INTEGER)")
        connection.commit()
    finally:
        connection.close()
    before = path.read_bytes()
    with pytest.raises(sqlite3.DatabaseError, match="versión de esquema"):
        initialize_database(path)
    assert path.read_bytes() == before


def test_create_database_is_not_importable():
    root = Path(__file__).resolve().parents[5]
    folder = root / "src-server" / "app" / "database" / "create_database"
    assert not folder.exists()
    with pytest.raises(ImportError):
        importlib.import_module("app.database.create_database")


def test_git_ignores_mango_db():
    root = Path(__file__).resolve().parents[5]
    if not (root / ".git").exists():
        pytest.skip("sin repositorio git, como en el contenedor de desarrollo")
    folder = "src-server/app/database/data"
    for name in ("mango.db", "mango.db-journal", "mango.db-wal", "mango.db-shm"):
        result = subprocess.run(
            ["git", "check-ignore", "-q", f"{folder}/{name}"],
            cwd=root,
        )
        assert result.returncode == 0, name


def test_creates_folder_if_missing(tmp_path):
    path = tmp_path / "data" / "mango.db"
    initialize_database(path)
    assert path.exists()


def test_failure_leaves_no_file(tmp_path, monkeypatch):
    schemas = tmp_path / "schemas"
    (schemas / "rutinas").mkdir(parents=True)
    (schemas / "rutinas" / "001_create_routines.sql").write_text(
        "CREATE TABLE ???;", encoding="utf-8"
    )
    monkeypatch.setattr(initialize, "SCHEMAS_FOLDER", schemas)
    path = tmp_path / "mango.db"
    with pytest.raises(sqlite3.Error):
        initialize_database(path)
    assert not path.exists()

def test_allowing_empty_sets_keeps_saved_exercises(tmp_path):
    path = tmp_path / "mango.db"
    connection = sqlite3.connect(path)
    for file_name in SCHEMA_FILES[:7]:
        connection.executescript(
            (SCHEMAS_FOLDER / file_name).read_text(encoding="utf-8")
        )
    connection.execute("INSERT INTO rutinas (id, dia, nombre) VALUES (1, 'lunes', 'Pecho')")
    connection.execute(
        "INSERT INTO ejercicios VALUES (1, 1, 'Press banca', 4, 8, 60.0, 1)"
    )
    connection.execute("PRAGMA user_version = 7")
    connection.commit()
    connection.close()

    initialize_database(path)

    connection = sqlite3.connect(path)
    try:
        rows = connection.execute("SELECT * FROM ejercicios").fetchall()
    finally:
        connection.close()
    assert rows == [(1, 1, "Press banca", 4, 8, 60.0, 1)]
