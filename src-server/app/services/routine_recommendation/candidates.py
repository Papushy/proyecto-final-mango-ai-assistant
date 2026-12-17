"""Ejercicios del catálogo que admite el formulario."""

from collections.abc import Sequence

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.model.training_reader import TrainingReader
from app.services.data_model.recommendation import RecommendationCriteria

# Un nivel admite los ejercicios de los anteriores.
_LEVELS = ("principiante", "intermedio", "avanzado")
NO_EQUIPMENT = "peso_corporal"


def find_candidates(
    training_reader: TrainingReader,
    criteria: RecommendationCriteria,
    joints: Sequence[str],
) -> list[CatalogExerciseSummary]:
    equipment = {*criteria.equipment, NO_EQUIPMENT}
    levels = _LEVELS[: _LEVELS.index(criteria.level) + 1]
    groups = set(criteria.muscle_groups) - set(criteria.injured_muscles)
    admitted = [
        exercise
        for exercise in training_reader.get_catalog_exercises(
            muscle_group=None,
            equipment=None,
            level=None,
            excluded_joints=joints,
        )
        if exercise.equipment in equipment
        and exercise.level in levels
        and exercise.primary_muscle_group in groups
    ]
    # Primero los del material elegido y, dentro de ellos, los del nivel pedido.
    return sorted(
        admitted,
        key=lambda e: (e.equipment == NO_EQUIPMENT, -_LEVELS.index(e.level)),
    )


def without_previous(
    candidates: Sequence[CatalogExerciseSummary], previous: Sequence[str]
) -> list[CatalogExerciseSummary]:
    # Un grupo sin ejercicios nuevos repite los suyos para no quedarse fuera.
    renewed = {
        e.primary_muscle_group for e in candidates if e.name not in previous
    }
    return [
        e
        for e in candidates
        if e.name not in previous or e.primary_muscle_group not in renewed
    ]
