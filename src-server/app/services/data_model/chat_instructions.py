from dataclasses import dataclass

from app.domain.data_model.training import CatalogExerciseSummary


@dataclass(frozen=True)
class ChatInstructions:
    """Lo que recibe el modelo y con lo que se comprueba su respuesta."""

    system_prompt: str
    # Todo el catálogo; vacío si no hay articulaciones que evitar.
    catalog: list[CatalogExerciseSummary]
    # Los que se pueden proponer con esas articulaciones.
    allowed: list[CatalogExerciseSummary]
    # Los que nombra el usuario: citarlos no es proponerlos.
    mentioned: list[CatalogExerciseSummary]
    swapping: bool
    # Las articulaciones que el usuario quiere evitar.
    joints: tuple[str, ...] = ()
