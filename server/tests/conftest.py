"""Fixtures compartidos: SQLite en memoria y servicio sobre el repositorio real."""

import pytest

from mango.infraestructura.base_de_datos import abrir_base
from mango.infraestructura.repositorio_rutinas_sqlite import RepositorioRutinasSqlite
from mango.servicios.rutinas import DatosRutina, Ejercicio, ServicioRutinas


@pytest.fixture
def conexion():
    conexion = abrir_base(":memory:")
    yield conexion
    conexion.close()


@pytest.fixture
def repositorio(conexion):
    return RepositorioRutinasSqlite(conexion)


@pytest.fixture
def servicio(repositorio):
    return ServicioRutinas(repositorio)


@pytest.fixture
def datos_pierna():
    return DatosRutina(
        dia="lunes",
        nombre="pierna",
        ejercicios=(
            Ejercicio("sentadillas", 3, 4, 100),
            Ejercicio("dominadas", 3, 8),
        ),
    )
