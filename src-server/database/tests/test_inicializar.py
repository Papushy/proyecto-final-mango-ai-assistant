import os
import sqlite3
import subprocess
from pathlib import Path

import pytest

from database import inicializar
from database.inicializar import inicializar_base


def tablas(ruta):
    conexion = sqlite3.connect(ruta)
    try:
        filas = conexion.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    finally:
        conexion.close()
    return sorted(f[0] for f in filas)


def test_crea_la_base_si_no_existe(tmp_path):
    ruta = tmp_path / "mango.db"
    inicializar_base(ruta)
    assert ruta.exists()
    assert tablas(ruta) == ["ejercicios", "rutinas"]


def test_no_modifica_una_base_existente(tmp_path):
    ruta = tmp_path / "mango.db"
    ruta.write_bytes(b"contenido previo")
    os.utime(ruta, (1_000_000_000, 1_000_000_000))
    mtime = ruta.stat().st_mtime_ns
    inicializar_base(ruta)
    assert ruta.read_bytes() == b"contenido previo"
    assert ruta.stat().st_mtime_ns == mtime


def test_git_ignora_mango_db():
    raiz = Path(__file__).resolve().parents[3]
    for nombre in ("mango.db", "mango.db-journal", "mango.db-wal", "mango.db-shm"):
        resultado = subprocess.run(
            ["git", "check-ignore", "-q", f"src-server/database/data/{nombre}"],
            cwd=raiz,
        )
        assert resultado.returncode == 0, nombre


def test_crea_la_carpeta_si_falta(tmp_path):
    ruta = tmp_path / "data" / "mango.db"
    inicializar_base(ruta)
    assert ruta.exists()


def test_fallo_al_crear_no_deja_fichero(tmp_path, monkeypatch):
    esquemas = tmp_path / "esquemas"
    esquemas.mkdir()
    (esquemas / "001_roto.sql").write_text("CREATE TABLE ???;", encoding="utf-8")
    monkeypatch.setattr(inicializar, "CARPETA_ESQUEMAS", esquemas)
    ruta = tmp_path / "mango.db"
    with pytest.raises(sqlite3.Error):
        inicializar_base(ruta)
    assert not ruta.exists()
