import sqlite3
from collections.abc import Collection
from dataclasses import dataclass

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


@dataclass(frozen=True)
class CatalogExercise:
    id: int
    name: str
    primary_muscle_group: str
    secondary_muscle_groups: tuple[str, ...]
    equipment: str
    level: str
    instructions: str
    joints: tuple[str, ...]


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
        conditions.append(
            "id NOT IN (SELECT ejercicio_id FROM catalogo_articulaciones "
            f"WHERE articulacion IN ({placeholders}))"
        )
        params.extend(joints_to_avoid)

    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    rows = _query(
        connection,
        "SELECT id, nombre, grupo_principal, material, nivel, instrucciones "
        f"FROM catalogo_ejercicios{where} ORDER BY id",
        tuple(params),
    ).fetchall()
    secondary_groups = _values_by_exercise(
        connection,
        "SELECT ejercicio_id, grupo FROM catalogo_grupos_secundarios "
        "ORDER BY ejercicio_id, grupo",
    )
    joints = _values_by_exercise(
        connection,
        "SELECT ejercicio_id, articulacion FROM catalogo_articulaciones "
        "ORDER BY ejercicio_id, articulacion",
    )
    return [
        CatalogExercise(
            id=row[0],
            name=row[1],
            primary_muscle_group=row[2],
            secondary_muscle_groups=secondary_groups.get(row[0], ()),
            equipment=row[3],
            level=row[4],
            instructions=row[5],
            joints=joints.get(row[0], ()),
        )
        for row in rows
    ]
