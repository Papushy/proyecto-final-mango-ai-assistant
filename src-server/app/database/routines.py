import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Routine:
    id: int
    weekday: str
    name: str


_SELECT_ROUTINE = "SELECT id, dia, nombre FROM rutinas"


def _to_routine(row: tuple) -> Routine:
    return Routine(id=row[0], weekday=row[1], name=row[2])


def create_routine(
    connection: sqlite3.Connection, *, weekday: str, name: str
) -> Routine:
    cursor = connection.execute(
        "INSERT INTO rutinas (dia, nombre) VALUES (?, ?)", (weekday, name)
    )
    return Routine(id=cursor.lastrowid, weekday=weekday, name=name)


def update_routine(
    connection: sqlite3.Connection, routine_id: int, *, weekday: str, name: str
) -> Routine | None:
    cursor = connection.execute(
        "UPDATE rutinas SET dia = ?, nombre = ? WHERE id = ?",
        (weekday, name, routine_id),
    )
    if cursor.rowcount == 0:
        return None
    return get_routine_by_id(connection, routine_id)


def delete_routine(connection: sqlite3.Connection, routine_id: int) -> bool:
    connection.execute("DELETE FROM ejercicios WHERE rutina_id = ?", (routine_id,))
    cursor = connection.execute("DELETE FROM rutinas WHERE id = ?", (routine_id,))
    return cursor.rowcount > 0


def get_routine_by_id(
    connection: sqlite3.Connection, routine_id: int
) -> Routine | None:
    row = connection.execute(
        _SELECT_ROUTINE + " WHERE id = ?", (routine_id,)
    ).fetchone()
    return None if row is None else _to_routine(row)


def get_routine_by_name(connection: sqlite3.Connection, name: str) -> list[Routine]:
    rows = connection.execute(
        _SELECT_ROUTINE + " WHERE nombre = ? ORDER BY id", (name,)
    ).fetchall()
    return [_to_routine(row) for row in rows]


def get_routine_by_weekday(
    connection: sqlite3.Connection, weekday: str
) -> Routine | None:
    row = connection.execute(
        _SELECT_ROUTINE + " WHERE dia = ?", (weekday,)
    ).fetchone()
    return None if row is None else _to_routine(row)
