"""Pruebas del repositorio SQLite sobre una base en memoria."""

import sqlite3
from unittest.mock import MagicMock

import pytest

from mango.infraestructura.repositorio_rutinas_sqlite import RepositorioRutinasSqlite
from mango.servicios.errores import ErrorDeDominio, ErrorTecnico
from mango.servicios.rutinas import DatosRutina, DiaSemana, Ejercicio


def _contar(conexion, tabla):
    return conexion.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]


def test_crear_y_leer_guarda_el_orden_de_los_ejercicios(repositorio, conexion):
    datos = DatosRutina(
        DiaSemana.SABADO, "x", (Ejercicio("a", 1, 1), Ejercicio("b", 2, 2, 3.5))
    )
    creada = repositorio.crear_rutina(datos)
    assert [e.nombre for e in creada.ejercicios] == ["a", "b"]
    ordenes = [
        f[0]
        for f in conexion.execute("SELECT orden FROM ejercicios ORDER BY orden")
    ]
    assert ordenes == [1, 2]
    assert repositorio.consultar_rutina_del_dia(DiaSemana.SABADO) == creada
    assert repositorio.consultar_rutina(creada.id) == creada
    assert repositorio.consultar_rutina(999) is None


def test_eliminar_rutina_borra_sus_ejercicios(repositorio, conexion, datos_pierna):
    creada = repositorio.crear_rutina(
        DatosRutina(DiaSemana.LUNES, datos_pierna.nombre, datos_pierna.ejercicios)
    )
    assert _contar(conexion, "ejercicios") == 2
    repositorio.eliminar_rutina(creada.id)
    assert repositorio.consultar_rutina(creada.id) is None
    assert _contar(conexion, "rutinas") == 0
    assert (
        conexion.execute(
            "SELECT COUNT(*) FROM ejercicios WHERE rutina_id = ?", (creada.id,)
        ).fetchone()[0]
        == 0
    )


def test_editar_no_deja_ejercicios_antiguos(repositorio, conexion):
    creada = repositorio.crear_rutina(
        DatosRutina(DiaSemana.LUNES, "x", (Ejercicio("a", 1, 1), Ejercicio("b", 1, 1)))
    )
    repositorio.editar_rutina(
        creada.id, DatosRutina(DiaSemana.LUNES, "y", (Ejercicio("c", 1, 1),))
    )
    assert _contar(conexion, "ejercicios") == 1


def test_restriccion_de_dia_unico_se_traduce_a_rutina_dia_taken(repositorio, conexion):
    datos = DatosRutina(DiaSemana.LUNES, "x", (Ejercicio("a", 1, 1),))
    repositorio.crear_rutina(datos)
    with pytest.raises(ErrorDeDominio) as info:
        repositorio.crear_rutina(datos)
    assert info.value.code == "rutina.dia.taken"
    assert isinstance(info.value.__cause__, sqlite3.IntegrityError)
    assert _contar(conexion, "rutinas") == 1
    assert _contar(conexion, "ejercicios") == 1


def test_nombre_con_sql_se_guarda_tal_cual(repositorio, conexion):
    nombre = "x'); DROP TABLE rutinas; --"
    creada = repositorio.crear_rutina(
        DatosRutina(DiaSemana.LUNES, nombre, (Ejercicio(nombre, 1, 1),))
    )
    leida = repositorio.consultar_rutina(creada.id)
    assert leida.nombre == nombre
    assert leida.ejercicios[0].nombre == nombre
    tablas = {
        f[0]
        for f in conexion.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"rutinas", "ejercicios", "version_esquema"} <= tablas


def test_fallo_de_sqlite_sin_significado_sale_como_error_tecnico():
    causa = sqlite3.OperationalError("disk I/O error con datos secretos")
    conexion = MagicMock()
    conexion.execute.side_effect = causa
    repo = RepositorioRutinasSqlite(conexion)
    with pytest.raises(ErrorTecnico) as info:
        repo.consultar_rutina(1)
    assert info.value.__cause__ is causa
    assert "secretos" not in str(info.value)
