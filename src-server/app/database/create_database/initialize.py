import sqlite3
from pathlib import Path

SCHEMAS_FOLDER = Path(__file__).parent / "queries"
DATABASE_PATH = Path(__file__).parent / "data" / "mango.db"
# La versión de cada esquema es su posición más uno y se guarda en user_version.
SCHEMA_FILES = (
    "001_create_routines.sql",
    "002_create_exercises.sql",
    "003_create_exercise_catalog.sql",
    "004_load_exercise_catalog.sql",
)
LATEST_VERSION = len(SCHEMA_FILES)
_UNVERSIONED_TABLES = {"rutinas", "ejercicios"}
_UNVERSIONED_TABLES_VERSION = 2


def _apply_schema(connection: sqlite3.Connection, file_name: str) -> None:
    connection.executescript((SCHEMAS_FOLDER / file_name).read_text(encoding="utf-8"))


def create_routines(connection: sqlite3.Connection) -> None:
    _apply_schema(connection, "001_create_routines.sql")


def create_exercises(connection: sqlite3.Connection) -> None:
    _apply_schema(connection, "002_create_exercises.sql")


def create_exercise_catalog(connection: sqlite3.Connection) -> None:
    _apply_schema(connection, "003_create_exercise_catalog.sql")


def load_exercise_catalog(connection: sqlite3.Connection) -> None:
    _apply_schema(connection, "004_load_exercise_catalog.sql")


def apply_schemas(connection: sqlite3.Connection) -> None:
    create_routines(connection)
    create_exercises(connection)
    create_exercise_catalog(connection)
    load_exercise_catalog(connection)
    connection.execute(f"PRAGMA user_version = {LATEST_VERSION}")


def _read_version(connection: sqlite3.Connection) -> int:
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > LATEST_VERSION:
        raise sqlite3.DatabaseError(
            f"La base tiene la versión de esquema {version} "
            f"y la última conocida es la {LATEST_VERSION}"
        )
    if version != 0:
        return version
    rows = connection.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    tables = {row[0] for row in rows}
    if not tables:
        return 0
    if tables == _UNVERSIONED_TABLES:
        return _UNVERSIONED_TABLES_VERSION
    raise sqlite3.DatabaseError(
        "La base no tiene versión de esquema y sus tablas no son las esperadas"
    )


def _upgrade_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        version = _read_version(connection)
        if version == LATEST_VERSION:
            return
        pending = "\n".join(
            (SCHEMAS_FOLDER / file_name).read_text(encoding="utf-8")
            for file_name in SCHEMA_FILES[version:]
        )
        # executescript confirma lo abierto antes de ejecutar: la transacción
        # va dentro del guion para que se aplique todo o nada.
        connection.executescript(
            f"BEGIN;\n{pending}\nPRAGMA user_version = {LATEST_VERSION};\nCOMMIT;"
        )
    except BaseException:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(path: Path) -> None:
    if path.exists():
        _upgrade_database(path)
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
