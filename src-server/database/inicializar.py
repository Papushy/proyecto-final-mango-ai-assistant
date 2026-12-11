import sqlite3
from pathlib import Path

CARPETA_ESQUEMAS = Path(__file__).parent / "queries"


def aplicar_esquemas(conexion: sqlite3.Connection) -> None:
    for esquema in sorted(CARPETA_ESQUEMAS.glob("*.sql")):
        conexion.executescript(esquema.read_text(encoding="utf-8"))


def inicializar_base(ruta: Path) -> None:
    if ruta.exists():
        return
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.unlink(missing_ok=True)
    conexion = sqlite3.connect(temporal)
    try:
        aplicar_esquemas(conexion)
        conexion.commit()
    except BaseException:
        conexion.close()
        temporal.unlink(missing_ok=True)
        raise
    conexion.close()
    temporal.replace(ruta)
