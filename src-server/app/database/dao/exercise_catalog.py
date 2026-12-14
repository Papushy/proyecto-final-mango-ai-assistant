import sqlite3
from collections.abc import Collection
from pathlib import Path

from app.database.data_model.catalog_exercise import (
    CatalogExercise,
    _to_catalog_exercise,
)

# Mismos valores que los CHECK de las tablas del catálogo.
MUSCLE_GROUPS = (
    "pecho",
    "espalda",
    "hombros",
    "biceps",
    "triceps",
    "antebrazos",
    "abdomen",
    "lumbar",
    "gluteos",
    "cuadriceps",
    "isquiotibiales",
    "aductores",
    "gemelos",
)
EQUIPMENT = (
    "peso_corporal",
    "mancuernas",
    "barra",
    "kettlebell",
    "maquina",
    "polea",
    "banda_elastica",
)
LEVELS = ("principiante", "intermedio", "avanzado")
JOINTS = ("hombro", "codo", "muneca", "columna", "cadera", "rodilla", "tobillo")


_QUERY_DIR = Path(__file__).resolve().parent.parent / "sqlite" / "query"


def _read(folder: str, file_name: str) -> str:
    return (_QUERY_DIR / folder / file_name).read_text(encoding="utf-8").strip()


_SELECT_CATALOG_EXERCISES = _read(
    "catalogo_ejercicios", "select_catalog_exercises.sql"
)
_SELECT_SECONDARY_GROUPS = _read(
    "catalogo_grupos_secundarios", "select_secondary_groups.sql"
)
_SELECT_JOINTS = _read("catalogo_articulaciones", "select_joints.sql")
_SELECT_EXERCISE_IDS_BY_JOINTS = _read(
    "catalogo_articulaciones", "select_exercise_ids_by_joints.sql"
)


def _query(
    connection: sqlite3.Connection, sql: str, params: tuple = ()
) -> sqlite3.Cursor:
    cursor = connection.cursor()
    cursor.row_factory = None
    return cursor.execute(sql, params)


def _check_value(filter_name: str, value: str, allowed: tuple[str, ...]) -> None:
    # El mensaje no lleva el valor recibido: puede revelar datos de salud.
    if value not in allowed:
        raise ValueError(
            f"Valor no admitido en {filter_name}; admitidos: {', '.join(allowed)}"
        )


def _values_by_exercise(
    connection: sqlite3.Connection, sql: str
) -> dict[int, tuple[str, ...]]:
    values: dict[int, tuple[str, ...]] = {}
    for exercise_id, value in _query(connection, sql):
        values[exercise_id] = values.get(exercise_id, ()) + (value,)
    return values


def get_catalog_exercises(
    connection: sqlite3.Connection,
    *,
    muscle_group: str | None = None,
    equipment: str | None = None,
    level: str | None = None,
    excluded_joints: Collection[str] = (),
) -> list[CatalogExercise]:
    conditions: list[str] = []
    params: list[str] = []
    for filter_name, column, value, allowed in (
        ("muscle_group", "grupo_principal", muscle_group, MUSCLE_GROUPS),
        ("equipment", "material", equipment, EQUIPMENT),
        ("level", "nivel", level, LEVELS),
    ):
        if value is None:
            continue
        _check_value(filter_name, value, allowed)
        conditions.append(f"{column} = ?")
        params.append(value)

    if isinstance(excluded_joints, str):
        raise ValueError(
            "excluded_joints debe ser una colección de articulaciones, no una cadena"
        )
    joints_to_avoid = tuple(excluded_joints)
    for joint in joints_to_avoid:
        _check_value("excluded_joints", joint, JOINTS)
    if joints_to_avoid:
        placeholders = ", ".join("?" * len(joints_to_avoid))
        subquery = _SELECT_EXERCISE_IDS_BY_JOINTS.format(placeholders=placeholders)
        conditions.append(f"id NOT IN ({subquery})")
        params.extend(joints_to_avoid)

    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    rows = _query(
        connection,
        _SELECT_CATALOG_EXERCISES.format(where=where),
        tuple(params),
    ).fetchall()
    secondary_groups = _values_by_exercise(connection, _SELECT_SECONDARY_GROUPS)
    joints = _values_by_exercise(connection, _SELECT_JOINTS)
    return [
        _to_catalog_exercise(
            row, secondary_groups.get(row[0], ()), joints.get(row[0], ())
        )
        for row in rows
    ]
