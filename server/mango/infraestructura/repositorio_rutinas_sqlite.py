"""Repositorio de rutinas sobre SQLite, con consultas parametrizadas."""

import sqlite3

from mango.servicios.errores import ErrorTecnico, error_de_dominio
from mango.servicios.rutinas import DatosRutina, DiaSemana, Ejercicio, Rutina

_RESTRICCION_DIA = "UNIQUE constraint failed: rutinas.dia"


def _traducir(error: sqlite3.Error) -> Exception:
    """Traduce un fallo de SQLite al error del catálogo o a un error técnico.

    El mensaje técnico es genérico: no lleva datos de la rutina. La causa va encadenada.
    """
    if isinstance(error, sqlite3.IntegrityError) and _RESTRICCION_DIA in str(error):
        return error_de_dominio("rutina.dia", "taken", error)
    tecnico = ErrorTecnico("Fallo del almacén de rutinas.")
    tecnico.__cause__ = error
    return tecnico


class RepositorioRutinasSqlite:
    """Implementa ``RepositorioRutinas``. Cada escritura va en su transacción."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._conexion = conexion

    def crear_rutina(self, datos: DatosRutina) -> Rutina:
        try:
            with self._conexion:
                cursor = self._conexion.execute(
                    "INSERT INTO rutinas (dia, nombre) VALUES (?, ?)",
                    (str(datos.dia), datos.nombre),
                )
                rutina_id = cursor.lastrowid
                self._insertar_ejercicios(rutina_id, datos.ejercicios)
            return self._leer(rutina_id)
        except sqlite3.Error as error:
            raise _traducir(error) from error

    def editar_rutina(self, rutina_id: int, datos: DatosRutina) -> Rutina:
        try:
            with self._conexion:
                cursor = self._conexion.execute(
                    "UPDATE rutinas SET dia = ?, nombre = ? WHERE id = ?",
                    (str(datos.dia), datos.nombre, rutina_id),
                )
                if cursor.rowcount == 0:
                    raise error_de_dominio("rutina", "missing")
                self._conexion.execute(
                    "DELETE FROM ejercicios WHERE rutina_id = ?", (rutina_id,)
                )
                self._insertar_ejercicios(rutina_id, datos.ejercicios)
            return self._leer(rutina_id)
        except sqlite3.Error as error:
            raise _traducir(error) from error

    def eliminar_rutina(self, rutina_id: int) -> None:
        try:
            with self._conexion:
                self._conexion.execute(
                    "DELETE FROM rutinas WHERE id = ?", (rutina_id,)
                )
        except sqlite3.Error as error:
            raise _traducir(error) from error

    def consultar_rutina(self, rutina_id: int) -> Rutina | None:
        try:
            return self._leer(rutina_id)
        except sqlite3.Error as error:
            raise _traducir(error) from error

    def consultar_rutina_del_dia(self, dia: DiaSemana) -> Rutina | None:
        try:
            fila = self._conexion.execute(
                "SELECT id FROM rutinas WHERE dia = ?", (str(dia),)
            ).fetchone()
            return self._leer(fila[0]) if fila else None
        except sqlite3.Error as error:
            raise _traducir(error) from error

    def consultar_semana(self) -> list[Rutina]:
        try:
            ids = [
                fila[0]
                for fila in self._conexion.execute("SELECT id FROM rutinas ORDER BY id")
            ]
            return [self._leer(rutina_id) for rutina_id in ids]
        except sqlite3.Error as error:
            raise _traducir(error) from error

    def _insertar_ejercicios(
        self, rutina_id: int, ejercicios: tuple[Ejercicio, ...]
    ) -> None:
        self._conexion.executemany(
            "INSERT INTO ejercicios "
            "(rutina_id, nombre, series, repeticiones, peso_kg, orden) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    rutina_id,
                    ejercicio.nombre,
                    ejercicio.series,
                    ejercicio.repeticiones,
                    ejercicio.peso_kg,
                    orden,
                )
                for orden, ejercicio in enumerate(ejercicios, start=1)
            ],
        )

    def _leer(self, rutina_id: int) -> Rutina | None:
        fila = self._conexion.execute(
            "SELECT id, dia, nombre FROM rutinas WHERE id = ?", (rutina_id,)
        ).fetchone()
        if fila is None:
            return None
        ejercicios = tuple(
            Ejercicio(nombre=nombre, series=series, repeticiones=repeticiones, peso_kg=peso)
            for nombre, series, repeticiones, peso in self._conexion.execute(
                "SELECT nombre, series, repeticiones, peso_kg FROM ejercicios "
                "WHERE rutina_id = ? ORDER BY orden",
                (rutina_id,),
            )
        )
        return Rutina(
            id=fila[0], dia=DiaSemana(fila[1]), nombre=fila[2], ejercicios=ejercicios
        )
