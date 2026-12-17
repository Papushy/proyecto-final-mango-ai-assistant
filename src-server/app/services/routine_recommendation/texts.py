"""Textos de la rutina recomendada."""

from collections.abc import Sequence

from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.domain.routine_rules import MAX_NAME_LENGTH
from app.services.data_model.recommendation import RecommendationCriteria

NOT_SAVED_PREFIX = "Rutina recomendada (todavía no está guardada):"
NO_EXERCISES = (
    "No hay ejercicios que cumplan esos datos. Cambia el material, el nivel o "
    "los grupos musculares."
)
WEIGHT_NOTE = (
    "Los pesos son orientativos para tu nivel (con mancuernas, por mancuerna): "
    "empieza con uno que controles y ajústalo."
)
NO_ALTERNATIVE = "No hay más ejercicios distintos con esos datos."
OBJECTIVE_LABELS = {
    "fuerza": "Fuerza",
    "hipertrofia": "Hipertrofia",
    "resistencia": "Resistencia",
    "forma_general": "Forma general",
}
_GROUP_LABELS = {
    "biceps": "bíceps",
    "triceps": "tríceps",
    "gluteos": "glúteos",
    "cuadriceps": "cuádriceps",
}


def routine_name(criteria: RecommendationCriteria, groups: Sequence[str]) -> str:
    # Lo escribe el servidor para que no lleve datos de salud.
    labels = ", ".join(group_label(g) for g in groups)
    return f"{OBJECTIVE_LABELS[criteria.objective]}: {labels}"[:MAX_NAME_LENGTH]


def group_label(group: str) -> str:
    return _GROUP_LABELS.get(group, group)


def with_injury_notice(content: str, injured: bool) -> str:
    return f"{PROFESSIONAL_NOTICE}\n\n{content}" if injured else content
