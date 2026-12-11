"""Pruebas del esquema y del arranque de la base."""

import sqlite3

import pytest

from mango.infraestructura.base_de_datos import (
    CARPETA_MIGRACIONES,
    RUTA_POR_DEFECTO,
    abrir_base,
    version_esquema,
)
from mango.infraestructura.repositorio_rutinas_sqlite import RepositorioRutinasSqlite
from mango.servicios.rutinas import DatosRutina, DiaSemana, Ejercicio

COLUMNAS_ESPERADAS = {
    "rutinas": {"id", "dia", "nombre"},
    "ejercicios": {
        "id",
        "rutina_id",
        "nombre",
        "series",
        "repeticiones",
        "peso_kg",
        "orden",
    },
    "version_esquema": {"version"},
}
PROHIBIDOS = ("salud", "lesion", "dolor", "animo", "ánimo", "comentario", "nota")


def _ultimo_script():
    return max(int(f.name.split("_")[0]) for f in CARPETA_MIGRACIONES.glob("*.sql"))


def test_esquema_solo_tiene_columnas_de_rutinas(conexion):
    tablas = {
        f[0]
        for f in conexion.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'"
        )
    }
    assert tablas == set(COLUMNAS_ESPERADAS)
    for tabla, esperadas in COLUMNAS_ESPERADAS.items():
        columnas = {f[1] for f in conexion.execute(f"PRAGMA table_info({tabla})")}
        assert columnas == esperadas
        for columna in columnas | {tabla}:
            assert not any(p in columna.lower() for p in PROHIBIDOS), columna


def test_ruta_por_defecto_cuelga_de_server_data():
    assert RUTA_POR_DEFECTO.parts[-3:] == ("server", "data", "mango.db")


def test_base_nueva_se_crea_con_su_version(tmp_path):
    ruta = tmp_path / "carpeta_nueva" / "mango.db"
    assert not ruta.parent.exists()
    conexion = abrir_base(ruta)
    try:
        assert ruta.exists()
        assert version_esquema(conexion) == _ultimo_script()
        tablas = {
            f[0]
            for f in conexion.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert {"rutinas", "ejercicios", "version_esquema"} <= tablas
        assert conexion.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conexion.execute("SELECT COUNT(*) FROM version_esquema").fetchone()[0] == 1
    finally:
        conexion.close()


def test_arrancar_dos_veces_no_repite_los_scripts(tmp_path):
    ruta = tmp_path / "mango.db"
    primera = abrir_base(ruta)
    RepositorioRutinasSqlite(primera).crear_rutina(
        DatosRutina(DiaSemana.LUNES, "pierna", (Ejercicio("a", 1, 1),))
    )
    version = version_esquema(primera)
    primera.close()
    # Si repitiera 001_rutinas.sql fallaría con "table already exists".
    segunda = abrir_base(ruta)
    try:
        assert version_esquema(segunda) == version
        assert segunda.execute("SELECT COUNT(*) FROM rutinas").fetchone()[0] == 1
    finally:
        segunda.close()


def test_aplica_solo_los_scripts_pendientes_en_orden(tmp_path):
    carpeta = tmp_path / "mig"
    carpeta.mkdir()
    (carpeta / "002_b.sql").write_text("CREATE TABLE b (x INTEGER);")
    (carpeta / "001_a.sql").write_text("CREATE TABLE a (x INTEGER);")
    (carpeta / "010_c.sql").write_text("CREATE TABLE c (x INTEGER);")
    ruta = tmp_path / "m.db"
    abrir_base(ruta, carpeta).close()
    (carpeta / "011_d.sql").write_text("CREATE TABLE d (x INTEGER);")
    conexion = abrir_base(ruta, carpeta)
    try:
        assert version_esquema(conexion) == 11
    finally:
        conexion.close()


def test_script_que_falla_deja_la_version_anterior(tmp_path):
    carpeta = tmp_path / "mig"
    carpeta.mkdir()
    (carpeta / "001_ok.sql").write_text("CREATE TABLE ok (x INTEGER);")
    ruta = tmp_path / "m.db"
    abrir_base(ruta, carpeta).close()
    (carpeta / "002_roto.sql").write_text(
        "CREATE TABLE medio (x INTEGER); INSERT INTO no_existe VALUES (1);"
    )
    with pytest.raises(sqlite3.Error):
        abrir_base(ruta, carpeta)
    conexion = sqlite3.connect(ruta)
    try:
        assert conexion.execute("SELECT version FROM version_esquema").fetchone()[0] == 1
        tablas = {
            f[0]
            for f in conexion.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "medio" not in tablas
        assert "ok" in tablas
    finally:
        conexion.close()
