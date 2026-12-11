"""Catálogo de errores de dominio y su fábrica."""

from enum import StrEnum


class Kind(StrEnum):
    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"


class ErrorDeDominio(Exception):
    """Fallo esperado de negocio, con categoría y código estables.

    La causa, si la hay, va en ``__cause__``.
    """

    def __init__(
        self, kind: Kind, code: str, message: str, entity: str, field: str | None = None
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code
        self.message = message
        self.entity = entity
        self.field = field


class ErrorTecnico(Exception):
    """Fallo del almacén sin significado de negocio.

    El mensaje es genérico; la causa original va en ``__cause__``.
    """


# código -> (kind, mensaje). Los mensajes nombran el campo y la regla, nunca el valor.
CATALOGO: dict[str, tuple[Kind, str]] = {
    "rutina.missing": (Kind.NOT_FOUND, "La rutina no existe."),
    "rutina.dia.invalid": (
        Kind.VALIDATION,
        "El día debe ser uno de lunes, martes, miércoles, jueves, viernes, sábado o domingo.",
    ),
    "rutina.dia.taken": (Kind.CONFLICT, "Ese día ya tiene una rutina."),
    "rutina.nombre.missing": (Kind.VALIDATION, "El nombre de la rutina es obligatorio."),
    "rutina.ejercicios.missing": (
        Kind.VALIDATION,
        "La rutina necesita al menos un ejercicio.",
    ),
    "ejercicio.nombre.missing": (
        Kind.VALIDATION,
        "El nombre del ejercicio es obligatorio.",
    ),
    "ejercicio.series.invalid": (
        Kind.VALIDATION,
        "Las series deben ser un entero mayor que 0.",
    ),
    "ejercicio.repeticiones.invalid": (
        Kind.VALIDATION,
        "Las repeticiones deben ser un entero mayor que 0.",
    ),
    "ejercicio.peso_kg.invalid": (
        Kind.VALIDATION,
        "El peso debe ser un número mayor que 0.",
    ),
}


def error_de_dominio(
    etiqueta: str, razon: str, causa: BaseException | None = None
) -> ErrorDeDominio:
    """Crea el error del catálogo ``etiqueta.razon``.

    ``entity`` y ``field`` salen de la etiqueta (``rutina.dia`` -> rutina, dia).
    Un código fuera del catálogo es un error de programación (``KeyError``).
    """
    code = f"{etiqueta}.{razon}"
    kind, message = CATALOGO[code]
    partes = etiqueta.split(".")
    entity = partes[0]
    field = partes[1] if len(partes) > 1 else None
    error = ErrorDeDominio(kind, code, message, entity, field)
    error.__cause__ = causa
    return error
