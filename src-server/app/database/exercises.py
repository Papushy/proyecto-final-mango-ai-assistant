import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Exercise:
    id: int
    routine_id: int
    name: str
    sets: int
    reps: int
    weight_kg: float | None
    order: int


_SELECT_EXERCISE = (
    "SELECT id, rutina_id, nombre, series, repeticiones, peso_kg, orden "
    "FROM ejercicios"
)


def _query(
    connection: sqlite3.Connection, sql: str, params: tuple
) -> sqlite3.Cursor:
    cursor = connection.cursor()
    cursor.row_factory = None
    return cursor.execute(sql, params)


def _to_exercise(row: tuple) -> Exercise:
    return Exercise(
        id=row[0],
        routine_id=row[1],
        name=row[2],
        sets=row[3],
        reps=row[4],
        weight_kg=row[5],
        order=row[6],
    )


def create_exercise(
    connection: sqlite3.Connection,
    *,
    routine_id: int,
    name: str,
    sets: int,
    reps: int,
    weight_kg: float | None,
    order: int,
) -> Exercise:
    cursor = connection.execute(
        "INSERT INTO ejercicios "
        "(rutina_id, nombre, series, repeticiones, peso_kg, orden) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (routine_id, name, sets, reps, weight_kg, order),
    )
    return Exercise(
        id=cursor.lastrowid,
        routine_id=routine_id,
        name=name,
        sets=sets,
        reps=reps,
        weight_kg=weight_kg,
        order=order,
    )


def update_exercise(
    connection: sqlite3.Connection,
    exercise_id: int,
    *,
    routine_id: int,
    name: str,
    sets: int,
    reps: int,
    weight_kg: float | None,
    order: int,
) -> Exercise | None:
    cursor = connection.execute(
        "UPDATE ejercicios SET rutina_id = ?, nombre = ?, series = ?, "
        "repeticiones = ?, peso_kg = ?, orden = ? WHERE id = ?",
        (routine_id, name, sets, reps, weight_kg, order, exercise_id),
    )
    if cursor.rowcount == 0:
        return None
    return get_exercise_by_id(connection, exercise_id)


def delete_exercise(connection: sqlite3.Connection, exercise_id: int) -> bool:
    cursor = connection.execute("DELETE FROM ejercicios WHERE id = ?", (exercise_id,))
    return cursor.rowcount > 0


def get_exercise_by_id(
    connection: sqlite3.Connection, exercise_id: int
) -> Exercise | None:
    row = _query(
        connection,
        _SELECT_EXERCISE + " WHERE id = ?", (exercise_id,)
    ).fetchone()
    return None if row is None else _to_exercise(row)


def get_exercises_by_name(
    connection: sqlite3.Connection, name: str
) -> list[Exercise]:
    rows = _query(
        connection,
        _SELECT_EXERCISE + " WHERE nombre = ? ORDER BY id", (name,)
    ).fetchall()
    return [_to_exercise(row) for row in rows]


def get_exercises_by_routine_id(
    connection: sqlite3.Connection, routine_id: int
) -> list[Exercise]:
    rows = _query(
        connection,
        _SELECT_EXERCISE + " WHERE rutina_id = ? ORDER BY orden, id", (routine_id,)
    ).fetchall()
    return [_to_exercise(row) for row in rows]
