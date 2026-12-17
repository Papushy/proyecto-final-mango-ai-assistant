import sqlite3
from pathlib import Path

from app.database.data_model.exercise import Exercise, _to_exercise

_QUERY_DIR = Path(__file__).resolve().parent.parent / "sqlite" / "query" / "ejercicios"


def _read(file_name: str) -> str:
    return (_QUERY_DIR / file_name).read_text(encoding="utf-8").strip()


_INSERT_EXERCISE = _read("insert_exercise.sql")
_UPDATE_EXERCISE = _read("update_exercise.sql")
_DELETE_EXERCISE = _read("delete_exercise.sql")
_SELECT_EXERCISE_BY_ID = _read("select_exercise_by_id.sql")
_SELECT_EXERCISES_BY_NAME = _read("select_exercises_by_name.sql")
_SELECT_EXERCISES_BY_ROUTINE_ID = _read("select_exercises_by_routine_id.sql")


def _query(
    connection: sqlite3.Connection, sql: str, params: tuple
) -> sqlite3.Cursor:
    cursor = connection.cursor()
    cursor.row_factory = None
    return cursor.execute(sql, params)


def create_exercise(
    connection: sqlite3.Connection,
    *,
    routine_id: int,
    name: str,
    sets: int | None,
    reps: int | None,
    weight_kg: float | None,
    order: int,
) -> Exercise:
    cursor = connection.execute(
        _INSERT_EXERCISE,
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
    sets: int | None,
    reps: int | None,
    weight_kg: float | None,
    order: int,
) -> Exercise | None:
    cursor = connection.execute(
        _UPDATE_EXERCISE,
        (routine_id, name, sets, reps, weight_kg, order, exercise_id),
    )
    if cursor.rowcount == 0:
        return None
    return get_exercise_by_id(connection, exercise_id)


def delete_exercise(connection: sqlite3.Connection, exercise_id: int) -> bool:
    cursor = connection.execute(_DELETE_EXERCISE, (exercise_id,))
    return cursor.rowcount > 0


def get_exercise_by_id(
    connection: sqlite3.Connection, exercise_id: int
) -> Exercise | None:
    row = _query(connection, _SELECT_EXERCISE_BY_ID, (exercise_id,)).fetchone()
    return None if row is None else _to_exercise(row)


def get_exercises_by_name(
    connection: sqlite3.Connection, name: str
) -> list[Exercise]:
    rows = _query(connection, _SELECT_EXERCISES_BY_NAME, (name,)).fetchall()
    return [_to_exercise(row) for row in rows]


def get_exercises_by_routine_id(
    connection: sqlite3.Connection, routine_id: int
) -> list[Exercise]:
    rows = _query(
        connection, _SELECT_EXERCISES_BY_ROUTINE_ID, (routine_id,)
    ).fetchall()
    return [_to_exercise(row) for row in rows]
