import sqlite3
from pathlib import Path

SCHEMAS_FOLDER = Path(__file__).parent / "queries"


def _apply_schema(connection: sqlite3.Connection, file_name: str) -> None:
    connection.executescript((SCHEMAS_FOLDER / file_name).read_text(encoding="utf-8"))


def create_routines(connection: sqlite3.Connection) -> None:
    _apply_schema(connection, "001_create_routines.sql")


def create_exercises(connection: sqlite3.Connection) -> None:
    _apply_schema(connection, "002_create_exercises.sql")


def apply_schemas(connection: sqlite3.Connection) -> None:
    create_routines(connection)
    create_exercises(connection)


def initialize_database(path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    connection = sqlite3.connect(temporary)
    try:
        apply_schemas(connection)
        connection.commit()
    except BaseException:
        connection.close()
        temporary.unlink(missing_ok=True)
        raise
    connection.close()
    temporary.replace(path)
