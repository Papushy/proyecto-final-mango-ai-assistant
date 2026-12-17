"""Comprueba lo que elige el modelo y completa la rutina."""

from collections.abc import Mapping, Sequence
from typing import Any

from app.domain.data_model.training import CatalogExerciseSummary, RoutineExercise
from app.domain.routine_rules import MAX_ROUTINE_EXERCISES
from app.domain.wording import normalize_text
from app.services.data_model.chat_message import ToolCall
from app.services.routine_recommendation.proposal import PROPOSE_ROUTINE

MAX_SETS = 10
MAX_REPS = 50
# Series y repeticiones cuando el modelo no da unas válidas.
_DEFAULTS = {
    "fuerza": (4, 5),
    "hipertrofia": (3, 10),
    "resistencia": (3, 15),
    "forma_general": (3, 12),
}


def complete(
    calls: Sequence[ToolCall],
    objective: str,
    groups: Sequence[str],
    candidates: Sequence[CatalogExerciseSummary],
    target: int,
) -> tuple[RoutineExercise, ...]:
    """Lo válido del modelo, con al menos un ejercicio por grupo."""
    by_name = {normalize_text(e.name): e for e in candidates}
    picked: dict[str, tuple[CatalogExerciseSummary, RoutineExercise]] = {}
    sets, reps = _DEFAULTS[objective]
    for item in _proposed(calls):
        name = item.get("name")
        if not isinstance(name, str):
            continue
        found = by_name.get(normalize_text(name))
        if found is None or found.name in picked:
            continue
        picked[found.name] = (
            found,
            RoutineExercise(
                found.name,
                _within(item.get("sets"), MAX_SETS, sets),
                _within(item.get("reps"), MAX_REPS, reps),
                None,
            ),
        )

    def add(exercise: CatalogExerciseSummary) -> None:
        picked[exercise.name] = (
            exercise,
            RoutineExercise(exercise.name, sets, reps, None),
        )

    for group in groups:
        if not any(c.primary_muscle_group == group for c, _ in picked.values()):
            add(next(e for e in candidates if e.primary_muscle_group == group))
    # Faltan ejercicios: se reparten entre los grupos.
    while len(picked) < target:
        counts = {group: 0 for group in groups}
        for catalog_exercise, _ in picked.values():
            counts[catalog_exercise.primary_muscle_group] += 1
        add(
            min(
                (e for e in candidates if e.name not in picked),
                key=lambda e: counts[e.primary_muscle_group],
            )
        )
    return tuple(exercise for _, exercise in picked.values())[
        :MAX_ROUTINE_EXERCISES
    ]


def _proposed(calls: Sequence[ToolCall]) -> list[Mapping[str, Any]]:
    for call in calls:
        if call.name != PROPOSE_ROUTINE or not isinstance(call.arguments, Mapping):
            continue
        items = call.arguments.get("exercises")
        if isinstance(items, (list, tuple)):
            return [item for item in items if isinstance(item, Mapping)]
    return []


def _within(value: Any, maximum: int, default: int) -> int:
    valid = type(value) is int and 0 < value <= maximum
    return value if valid else default
