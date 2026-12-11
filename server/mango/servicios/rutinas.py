"""Servicio de rutinas: tipos, puerto del repositorio y casos de uso."""

import math
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from mango.servicios.errores import error_de_dominio


class DiaSemana(StrEnum):
    """Días válidos. El orden de declaración es el de la semana."""

    LUNES = "lunes"
    MARTES = "martes"
    MIERCOLES = "miércoles"
    JUEVES = "jueves"
    VIERNES = "viernes"
    SABADO = "sábado"
    DOMINGO = "domingo"


_ORDEN_SEMANA = {dia: posicion for posicion, dia in enumerate(DiaSemana)}


@dataclass(frozen=True)
class Ejercicio:
    nombre: str
    series: int
    repeticiones: int
    peso_kg: float | None = None


@dataclass(frozen=True)
class DatosRutina:
    """Entrada de crear y editar. Acepta una lista de ejercicios y la guarda como tupla."""

    dia: DiaSemana | str
    nombre: str
    ejercicios: tuple[Ejercicio, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "ejercicios", tuple(self.ejercicios))


@dataclass(frozen=True)
class Rutina:
    id: int
    dia: DiaSemana
    nombre: str
    ejercicios: tuple[Ejercicio, ...]


class RepositorioRutinas(Protocol):
    """Puerto de persistencia. Recibe datos ya validados y normalizados."""

    def crear_rutina(self, datos: DatosRutina) -> Rutina: ...

    def editar_rutina(self, rutina_id: int, datos: DatosRutina) -> Rutina: ...

    def eliminar_rutina(self, rutina_id: int) -> None: ...

    def consultar_rutina(self, rutina_id: int) -> Rutina | None: ...

    def consultar_rutina_del_dia(self, dia: DiaSemana) -> Rutina | None: ...

    def consultar_semana(self) -> list[Rutina]: ...


def _a_dia(valor: object) -> DiaSemana:
    if isinstance(valor, DiaSemana):
        return valor
    if isinstance(valor, str):
        try:
            return DiaSemana(valor)
        except ValueError:
            pass
    raise error_de_dominio("rutina.dia", "invalid")


def _texto_obligatorio(valor: object, etiqueta: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise error_de_dominio(etiqueta, "missing")
    return valor.strip()


def _entero_positivo(valor: object, etiqueta: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise error_de_dominio(etiqueta, "invalid")
    return valor


def _peso(valor: object) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise error_de_dominio("ejercicio.peso_kg", "invalid")
    peso = float(valor)
    if not math.isfinite(peso) or peso <= 0:
        raise error_de_dominio("ejercicio.peso_kg", "invalid")
    return peso


def _normalizar(datos: DatosRutina) -> DatosRutina:
    dia = _a_dia(datos.dia)
    nombre = _texto_obligatorio(datos.nombre, "rutina.nombre")
    if not datos.ejercicios:
        raise error_de_dominio("rutina.ejercicios", "missing")
    ejercicios = tuple(
        Ejercicio(
            nombre=_texto_obligatorio(ejercicio.nombre, "ejercicio.nombre"),
            series=_entero_positivo(ejercicio.series, "ejercicio.series"),
            repeticiones=_entero_positivo(
                ejercicio.repeticiones, "ejercicio.repeticiones"
            ),
            peso_kg=_peso(ejercicio.peso_kg),
        )
        for ejercicio in datos.ejercicios
    )
    return DatosRutina(dia=dia, nombre=nombre, ejercicios=ejercicios)


class ServicioRutinas:
    def __init__(self, repositorio: RepositorioRutinas) -> None:
        self._repositorio = repositorio

    def crear_rutina(self, datos: DatosRutina) -> Rutina:
        normalizados = _normalizar(datos)
        if self._repositorio.consultar_rutina_del_dia(normalizados.dia) is not None:
            raise error_de_dominio("rutina.dia", "taken")
        return self._repositorio.crear_rutina(normalizados)

    def editar_rutina(self, rutina_id: int, datos: DatosRutina) -> Rutina:
        normalizados = _normalizar(datos)
        if self._repositorio.consultar_rutina(rutina_id) is None:
            raise error_de_dominio("rutina", "missing")
        del_dia = self._repositorio.consultar_rutina_del_dia(normalizados.dia)
        if del_dia is not None and del_dia.id != rutina_id:
            raise error_de_dominio("rutina.dia", "taken")
        return self._repositorio.editar_rutina(rutina_id, normalizados)

    def eliminar_rutina(self, rutina_id: int) -> None:
        if self._repositorio.consultar_rutina(rutina_id) is None:
            raise error_de_dominio("rutina", "missing")
        self._repositorio.eliminar_rutina(rutina_id)

    def consultar_rutina(self, rutina_id: int) -> Rutina:
        rutina = self._repositorio.consultar_rutina(rutina_id)
        if rutina is None:
            raise error_de_dominio("rutina", "missing")
        return rutina

    def consultar_rutina_del_dia(self, dia: DiaSemana | str) -> Rutina | None:
        return self._repositorio.consultar_rutina_del_dia(_a_dia(dia))

    def consultar_semana(self) -> list[Rutina]:
        return sorted(
            self._repositorio.consultar_semana(),
            key=lambda rutina: _ORDEN_SEMANA[rutina.dia],
        )
