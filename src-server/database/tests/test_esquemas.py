import sqlite3

import pytest

from database.inicializar import aplicar_esquemas

COLUMNAS_RUTINAS = [
    ("id", "INTEGER", 0, 1),
    ("dia", "TEXT", 1, 0),
    ("nombre", "TEXT", 1, 0),
]
COLUMNAS_EJERCICIOS = [
    ("id", "INTEGER", 0, 1),
    ("rutina_id", "INTEGER", 1, 0),
    ("nombre", "TEXT", 1, 0),
    ("series", "INTEGER", 1, 0),
    ("repeticiones", "INTEGER", 1, 0),
    ("peso_kg", "REAL", 0, 0),
    ("orden", "INTEGER", 1, 0),
]


@pytest.fixture
def conexion():
    conexion = sqlite3.connect(":memory:")
    aplicar_esquemas(conexion)
    yield conexion
    conexion.close()


def columnas(conexion, tabla):
    filas = conexion.execute(f"PRAGMA table_info({tabla})").fetchall()
    return [(f[1], f[2], f[3], f[5]) for f in filas]


def test_esquemas_crean_las_dos_tablas_con_sus_columnas(conexion):
    tablas = conexion.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    assert sorted(t[0] for t in tablas) == ["ejercicios", "rutinas"]
    assert columnas(conexion, "rutinas") == COLUMNAS_RUTINAS
    assert columnas(conexion, "ejercicios") == COLUMNAS_EJERCICIOS
    claves = conexion.execute("PRAGMA foreign_key_list(ejercicios)").fetchall()
    assert len(claves) == 1
    assert claves[0][2:5] == ("rutinas", "rutina_id", "id")
    assert claves[0][6] == "CASCADE"


def test_una_sola_rutina_por_dia(conexion):
    conexion.execute("INSERT INTO rutinas (dia, nombre) VALUES ('lunes', 'Pecho')")
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("INSERT INTO rutinas (dia, nombre) VALUES ('lunes', 'Espalda')")


def test_dia_fuera_de_la_semana_se_rechaza(conexion):
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("INSERT INTO rutinas (dia, nombre) VALUES ('festivo', 'Pecho')")


def test_peso_vacio_para_peso_corporal(conexion):
    conexion.execute("INSERT INTO rutinas (id, dia, nombre) VALUES (1, 'lunes', 'Pecho')")
    conexion.execute(
        "INSERT INTO ejercicios (rutina_id, nombre, series, repeticiones, orden) "
        "VALUES (1, 'Flexiones', 3, 10, 1)"
    )
    peso = conexion.execute("SELECT peso_kg FROM ejercicios").fetchone()[0]
    assert peso is None


def test_columnas_son_solo_las_de_rutinas(conexion):
    nombres_rutinas = [c[0] for c in COLUMNAS_RUTINAS]
    nombres_ejercicios = [c[0] for c in COLUMNAS_EJERCICIOS]
    assert [c[0] for c in columnas(conexion, "rutinas")] == nombres_rutinas
    assert [c[0] for c in columnas(conexion, "ejercicios")] == nombres_ejercicios


def test_ejercicio_sin_rutina_se_rechaza(conexion):
    conexion.execute("PRAGMA foreign_keys = ON")
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute(
            "INSERT INTO ejercicios (rutina_id, nombre, series, repeticiones, orden) "
            "VALUES (99, 'Flexiones', 3, 10, 1)"
        )
