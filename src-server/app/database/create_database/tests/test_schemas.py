import sqlite3

import pytest

from app.database.create_database.initialize import (
    apply_schemas,
    create_exercises,
    create_routines,
)

ROUTINES_COLUMNS = [
    ("id", "INTEGER", 0, 1),
    ("dia", "TEXT", 1, 0),
    ("nombre", "TEXT", 1, 0),
]
EXERCISES_COLUMNS = [
    ("id", "INTEGER", 0, 1),
    ("rutina_id", "INTEGER", 1, 0),
    ("nombre", "TEXT", 1, 0),
    ("series", "INTEGER", 1, 0),
    ("repeticiones", "INTEGER", 1, 0),
    ("peso_kg", "REAL", 0, 0),
    ("orden", "INTEGER", 1, 0),
]


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    apply_schemas(connection)
    yield connection
    connection.close()


def columns(connection, table):
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return [(r[1], r[2], r[3], r[5]) for r in rows]


def test_schemas_create_all_tables_with_their_columns(connection):
    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    assert sorted(t[0] for t in tables) == sorted(
        [
            "catalogo_articulaciones",
            "catalogo_ejercicios",
            "catalogo_grupos_secundarios",
            "ejercicios",
            "rutinas",
        ]
    )
    assert columns(connection, "rutinas") == ROUTINES_COLUMNS
    assert columns(connection, "ejercicios") == EXERCISES_COLUMNS
    keys = connection.execute("PRAGMA foreign_key_list(ejercicios)").fetchall()
    assert len(keys) == 1
    assert keys[0][2:5] == ("rutinas", "rutina_id", "id")
    assert keys[0][6] == "CASCADE"


def test_catalog_accepts_only_vocabulary_values(connection):
    from app.database.exercise_catalog import EQUIPMENT, JOINTS, LEVELS, MUSCLE_GROUPS

    connection.execute(
        "INSERT INTO catalogo_ejercicios (id, nombre, grupo_principal, material, nivel, "
        "instrucciones) VALUES (900, 'Prueba vocabulario', ?, ?, ?, 'texto')",
        (MUSCLE_GROUPS[0], EQUIPMENT[0], LEVELS[0]),
    )
    connection.execute(
        "INSERT INTO catalogo_grupos_secundarios (ejercicio_id, grupo) VALUES (900, ?)",
        (MUSCLE_GROUPS[1],),
    )
    connection.execute(
        "INSERT INTO catalogo_articulaciones (ejercicio_id, articulacion) VALUES (900, ?)",
        (JOINTS[0],),
    )
    connection.commit()
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO catalogo_ejercicios (id, nombre, grupo_principal, material, nivel, "
            "instrucciones) VALUES (901, 'Otro', 'piernas', 'barra', 'principiante', 'texto')"
        )


TABLES_QUERY = "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"


def test_create_routines_creates_only_rutinas():
    connection = sqlite3.connect(":memory:")
    try:
        create_routines(connection)
        assert [r[0] for r in connection.execute(TABLES_QUERY)] == ["rutinas"]
        assert columns(connection, "rutinas") == ROUTINES_COLUMNS
    finally:
        connection.close()


def test_create_exercises_adds_ejercicios():
    connection = sqlite3.connect(":memory:")
    try:
        create_routines(connection)
        create_exercises(connection)
        assert sorted(r[0] for r in connection.execute(TABLES_QUERY)) == ["ejercicios", "rutinas"]
        assert columns(connection, "ejercicios") == EXERCISES_COLUMNS
    finally:
        connection.close()


def test_one_routine_per_day(connection):
    connection.execute("INSERT INTO rutinas (dia, nombre) VALUES ('lunes', 'Pecho')")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("INSERT INTO rutinas (dia, nombre) VALUES ('lunes', 'Espalda')")


def test_day_outside_the_week_is_rejected(connection):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("INSERT INTO rutinas (dia, nombre) VALUES ('festivo', 'Pecho')")


def test_empty_weight_for_bodyweight(connection):
    connection.execute("INSERT INTO rutinas (id, dia, nombre) VALUES (1, 'lunes', 'Pecho')")
    connection.execute(
        "INSERT INTO ejercicios (rutina_id, nombre, series, repeticiones, orden) "
        "VALUES (1, 'Flexiones', 3, 10, 1)"
    )
    weight = connection.execute("SELECT peso_kg FROM ejercicios").fetchone()[0]
    assert weight is None


def test_columns_are_only_routine_ones(connection):
    routines_names = [c[0] for c in ROUTINES_COLUMNS]
    exercises_names = [c[0] for c in EXERCISES_COLUMNS]
    assert [c[0] for c in columns(connection, "rutinas")] == routines_names
    assert [c[0] for c in columns(connection, "ejercicios")] == exercises_names


def test_exercise_without_routine_is_rejected(connection):
    connection.execute("PRAGMA foreign_keys = ON")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO ejercicios (rutina_id, nombre, series, repeticiones, orden) "
            "VALUES (99, 'Flexiones', 3, 10, 1)"
        )
