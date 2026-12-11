"""Apertura de la base SQLite y aplicación de los scripts de esquema."""

import re
import sqlite3
from pathlib import Path

RUTA_POR_DEFECTO = Path(__file__).resolve().parents[2] / "data" / "mango.db"
CARPETA_MIGRACIONES = Path(__file__).resolve().parent / "migraciones"

_PATRON_SCRIPT = re.compile(r"^(\d+)_.+\.sql$")


def abrir_base(
    ruta: Path | str = RUTA_POR_DEFECTO,
    carpeta_migraciones: Path = CARPETA_MIGRACIONES,
) -> sqlite3.Connection:
    """Abre la base, activa las claves ajenas y aplica los scripts pendientes.

    Crea el fichero y su carpeta si no existen (salvo con ``":memory:"``).
    Si un script falla, cierra la conexión y deja subir el error.
    """
    if str(ruta) != ":memory:":
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    try:
        conexion.execute("PRAGMA foreign_keys = ON")
        aplicar_migraciones(conexion, carpeta_migraciones)
    except BaseException:
        conexion.close()
        raise
    return conexion


def version_esquema(conexion: sqlite3.Connection) -> int:
    """Número del último script aplicado, o 0 si no hay ninguno."""
    fila = conexion.execute("SELECT version FROM version_esquema").fetchone()
    return fila[0] if fila else 0


def _scripts(carpeta: Path) -> list[tuple[int, Path]]:
    encontrados = []
    for fichero in carpeta.iterdir():
        coincidencia = _PATRON_SCRIPT.match(fichero.name)
        if coincidencia:
            encontrados.append((int(coincidencia.group(1)), fichero))
    return sorted(encontrados)


def aplicar_migraciones(conexion: sqlite3.Connection, carpeta: Path) -> int:
    """Aplica en orden los scripts de número mayor que la versión guardada.

    Cada script y la actualización de su versión van en una misma transacción:
    si el script falla, se deshace todo y el error sube con su causa.
    Devuelve la versión final.
    """
    conexion.execute(
        "CREATE TABLE IF NOT EXISTS version_esquema (version INTEGER NOT NULL)"
    )
    if conexion.execute("SELECT COUNT(*) FROM version_esquema").fetchone()[0] == 0:
        conexion.execute("INSERT INTO version_esquema (version) VALUES (0)")
    conexion.commit()

    actual = version_esquema(conexion)
    for numero, fichero in _scripts(carpeta):
        if numero <= actual:
            continue
        sql = fichero.read_text(encoding="utf-8")
        # El número sale del nombre del fichero y es un entero: no es entrada del usuario.
        try:
            conexion.executescript(
                f"BEGIN;\n{sql}\nUPDATE version_esquema SET version = {int(numero)};\nCOMMIT;"
            )
        except BaseException:
            if conexion.in_transaction:
                conexion.rollback()
            raise
        actual = numero
    return actual
