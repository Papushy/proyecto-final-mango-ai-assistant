"""Series, repeticiones y peso de la rutina recomendada."""

from collections.abc import Sequence
from dataclasses import replace

from app.domain.data_model.training import CatalogExerciseSummary, RoutineExercise
from app.domain.load_policy import LOAD_FIELDS
from app.domain.weight_guide import suggested_weight
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.routine_changes.corrections import allowed_fields


def requested_loads(
    criteria: RecommendationCriteria, messages: Sequence[ChatMessage]
) -> frozenset[str]:
    if criteria.include_loads:
        return frozenset(LOAD_FIELDS)
    return allowed_fields(messages, criteria.beginner)


def with_loads(
    exercises: Sequence[RoutineExercise], allowed: frozenset[str]
) -> tuple[RoutineExercise, ...]:
    empty = {field: None for field in LOAD_FIELDS if field not in allowed}
    return tuple(replace(exercise, **empty) for exercise in exercises)


def with_weights(
    exercises: Sequence[RoutineExercise],
    candidates: Sequence[CatalogExerciseSummary],
    level: str,
) -> tuple[RoutineExercise, ...]:
    by_name = {e.name: e for e in candidates}
    return tuple(
        replace(
            exercise,
            weight_kg=suggested_weight(
                by_name[exercise.name].primary_muscle_group,
                by_name[exercise.name].equipment,
                level,
            ),
        )
        for exercise in exercises
    )
