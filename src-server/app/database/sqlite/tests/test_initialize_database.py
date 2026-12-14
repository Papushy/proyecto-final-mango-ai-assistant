import importlib
import os
import sqlite3
import subprocess
from pathlib import Path

import pytest

from app.database.sqlite import initialize
from app.database.sqlite.initialize import initialize_database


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
    assert tables(path) == ["ejercicios", "rutinas"]


def test_does_not_modify_existing_database(tmp_path):
    path = tmp_path / "mango.db"
    path.write_bytes(b"contenido previo")
    os.utime(path, (1_000_000_000, 1_000_000_000))
    mtime = path.stat().st_mtime_ns
    initialize_database(path)
    assert path.read_bytes() == b"contenido previo"
    assert path.stat().st_mtime_ns == mtime


def test_create_database_is_not_importable():
    root = Path(__file__).resolve().parents[5]
    folder = root / "src-server" / "app" / "database" / "create_database"
    assert not folder.exists()
    with pytest.raises(ImportError):
        importlib.import_module("app.database.create_database")


def test_git_ignores_mango_db():
    root = Path(__file__).resolve().parents[5]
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
