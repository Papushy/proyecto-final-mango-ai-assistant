import sqlite3
from pathlib import Path

from app.database.data_model.routine import Routine, _to_routine

_QUERY_DIR = Path(__file__).resolve().parent.parent / "sqlite" / "query" / "rutinas"
_EXERCISES_QUERY_DIR = (
    Path(__file__).resolve().parent.parent / "sqlite" / "query" / "ejercicios"
)


def _read(folder: Path, file_name: str) -> str:
    return (folder / file_name).read_text(encoding="utf-8").strip()


_INSERT_ROUTINE = _read(_QUERY_DIR, "insert_routine.sql")
_UPDATE_ROUTINE = _read(_QUERY_DIR, "update_routine.sql")
_DELETE_ROUTINE = _read(_QUERY_DIR, "delete_routine.sql")
_DELETE_EXERCISES_BY_ROUTINE_ID = _read(
    _EXERCISES_QUERY_DIR, "delete_exercises_by_routine_id.sql"
)
_SELECT_ROUTINES = _read(_QUERY_DIR, "select_routines.sql")
_SELECT_ROUTINE_BY_ID = _read(_QUERY_DIR, "select_routine_by_id.sql")
_SELECT_ROUTINES_BY_NAME = _read(_QUERY_DIR, "select_routines_by_name.sql")
_SELECT_ROUTINE_BY_WEEKDAY = _read(_QUERY_DIR, "select_routine_by_weekday.sql")


def _query(
    connection: sqlite3.Connection, sql: str, params: tuple
) -> sqlite3.Cursor:
    cursor = connection.cursor()
    cursor.row_factory = None
    return cursor.execute(sql, params)


def create_routine(
    connection: sqlite3.Connection, *, weekday: str, name: str
) -> Routine:
    cursor = connection.execute(_INSERT_ROUTINE, (weekday, name))
    return Routine(id=cursor.lastrowid, weekday=weekday, name=name)


def update_routine(
    connection: sqlite3.Connection, routine_id: int, *, weekday: str, name: str
) -> Routine | None:
    cursor = connection.execute(_UPDATE_ROUTINE, (weekday, name, routine_id))
    if cursor.rowcount == 0:
        return None
    return get_routine_by_id(connection, routine_id)


def delete_routine(connection: sqlite3.Connection, routine_id: int) -> bool:
    cursor = connection.execute(_DELETE_ROUTINE, (routine_id,))
    if cursor.rowcount == 0:
        return False
    connection.execute(_DELETE_EXERCISES_BY_ROUTINE_ID, (routine_id,))
    return True


def get_routine_by_id(
    connection: sqlite3.Connection, routine_id: int
) -> Routine | None:
    row = _query(connection, _SELECT_ROUTINE_BY_ID, (routine_id,)).fetchone()
    return None if row is None else _to_routine(row)


def get_routine_by_name(connection: sqlite3.Connection, name: str) -> list[Routine]:
    rows = _query(connection, _SELECT_ROUTINES_BY_NAME, (name,)).fetchall()
    return [_to_routine(row) for row in rows]


def get_routine_by_weekday(
    connection: sqlite3.Connection, weekday: str
) -> Routine | None:
    row = _query(connection, _SELECT_ROUTINE_BY_WEEKDAY, (weekday,)).fetchone()
    return None if row is None else _to_routine(row)


def get_routines(connection: sqlite3.Connection) -> list[Routine]:
    rows = _query(connection, _SELECT_ROUTINES, ()).fetchall()
    return [_to_routine(row) for row in rows]
