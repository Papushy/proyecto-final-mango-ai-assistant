"""Raíz de composición: abre la base y conecta repositorio y servicio."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from mango.infraestructura.base_de_datos import RUTA_POR_DEFECTO, abrir_base
from mango.infraestructura.repositorio_rutinas_sqlite import RepositorioRutinasSqlite
from mango.servicios.rutinas import ServicioRutinas


@contextmanager
def servicio_rutinas(ruta: Path | str = RUTA_POR_DEFECTO) -> Iterator[ServicioRutinas]:
    """Entrega un ``ServicioRutinas`` sobre la base de ``ruta`` y la cierra al salir."""
    conexion = abrir_base(ruta)
    try:
        yield ServicioRutinas(RepositorioRutinasSqlite(conexion))
    finally:
        conexion.close()
