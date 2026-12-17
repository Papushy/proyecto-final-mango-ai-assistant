"""Rutina recomendada a partir de los datos del formulario.

El servidor decide qué ejercicios se admiten y comprueba lo que elige el
modelo. Las lesiones solo sirven para filtrar: no llegan al modelo ni se
guardan.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.domain.data_model.training import (
    CatalogExerciseSummary,
    RoutineDetail,
    RoutineExercise,
)
from app.domain.joint_safety import (
    PROFESSIONAL_NOTICE,
    allowed_list,
    joints_to_avoid,
)
from app.domain.load_policy import LOAD_FIELDS
from app.domain.model.training_reader import TrainingReader
from app.domain.routine_rules import MAX_NAME_LENGTH, MAX_ROUTINE_EXERCISES
from app.domain.weight_guide import suggested_weight
from app.domain.wording import describe_routine, normalize_text
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolDefinition
from app.services.data_model.recommendation import (
    Recommendation,
    RecommendationCriteria,
)
from app.services.model.chat_model import ChatModel
from app.services.routine_changes import allowed_fields

PROPOSE_ROUTINE = "propose_routine"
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
MIN_EXERCISES = 5
MAX_SETS = 10
MAX_REPS = 50
# Series y repeticiones cuando el modelo no da unas válidas.
_DEFAULTS = {
    "fuerza": (4, 5),
    "hipertrofia": (3, 10),
    "resistencia": (3, 15),
    "forma_general": (3, 12),
}
_OBJECTIVE_LABELS = {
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
# Un nivel admite los ejercicios de los anteriores.
_LEVELS = ("principiante", "intermedio", "avanzado")
NO_EQUIPMENT = "peso_corporal"

PROPOSE_ROUTINE_TOOL = ToolDefinition(
    PROPOSE_ROUTINE,
    "Propone los ejercicios de la rutina, elegidos entre los admitidos.",
    {
        "type": "object",
        "properties": {
            "exercises": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "sets": {"type": "integer", "minimum": 1},
                        "reps": {"type": "integer", "minimum": 1},
                    },
                    "required": ["name", "sets", "reps"],
                },
            }
        },
        "required": ["exercises"],
    },
)


def recommend_routine(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    messages: Sequence[ChatMessage],
    criteria: RecommendationCriteria,
) -> Recommendation:
    # A las articulaciones marcadas se suman las ya mencionadas en el chat.
    joints = tuple(
        dict.fromkeys((*criteria.injured_joints, *joints_to_avoid(messages)))
    )
    candidates = _candidates(training_reader, criteria, joints)
    injured = bool(joints or criteria.injured_muscles)
    if not candidates:
        return Recommendation(_with_notice(NO_EXERCISES, injured))
    fresh = _without_previous(candidates, criteria.previous)
    groups = tuple(
        group
        for group in criteria.muscle_groups
        if any(e.primary_muscle_group == group for e in fresh)
    )
    target = min(
        max(len(groups), MIN_EXERCISES), len(fresh), MAX_ROUTINE_EXERCISES
    )
    chosen = _ask_model(chat_model, criteria, fresh, target)
    exercises = _with_loads(
        _with_weights(
            _complete(chosen, criteria.objective, groups, fresh, target),
            fresh,
            # El ajuste de la app manda sobre el nivel del formulario.
            "principiante" if criteria.beginner else criteria.level,
        ),
        _loads(criteria, messages),
    )
    routine = RoutineDetail(criteria.day, _name(criteria, groups), exercises)

    content = f"{NOT_SAVED_PREFIX}\n{describe_routine(routine)}"
    if any(e.weight_kg is not None for e in exercises):
        content += f"\n\n{WEIGHT_NOTE}"
    missing = [g for g in criteria.muscle_groups if g not in groups]
    if missing:
        content += (
            "\n\nSin ejercicios admitidos para: "
            f"{', '.join(_group_label(g) for g in missing)}."
        )
    if criteria.previous and {e.name for e in exercises} == set(criteria.previous):
        content += f"\n\n{NO_ALTERNATIVE}"
    return Recommendation(_with_notice(content, injured), routine)


def _loads(
    criteria: RecommendationCriteria, messages: Sequence[ChatMessage]
) -> frozenset[str]:
    if criteria.include_loads:
        return frozenset(LOAD_FIELDS)
    return allowed_fields(messages, criteria.beginner)


def _with_loads(
    exercises: Sequence[RoutineExercise], allowed: frozenset[str]
) -> tuple[RoutineExercise, ...]:
    empty = {field: None for field in LOAD_FIELDS if field not in allowed}
    return tuple(replace(exercise, **empty) for exercise in exercises)


def _candidates(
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


def _with_weights(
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


def _without_previous(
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


def _ask_model(
    chat_model: ChatModel,
    criteria: RecommendationCriteria,
    candidates: Sequence[CatalogExerciseSummary],
    target: int,
) -> tuple[ToolCall, ...]:
    prompt = (
        "Eres un entrenador. Elige los ejercicios de una rutina y llama a "
        f"{PROPOSE_ROUTINE}. Objetivo: {_OBJECTIVE_LABELS[criteria.objective]}. "
        f"Nivel: {criteria.level}. Elige {target} ejercicios, al menos uno de "
        "cada grupo, con sus series y repeticiones. Usa solo estos, con su "
        f"nombre exacto:\n{allowed_list(candidates)}"
    )
    try:
        reply = chat_model.chat(
            [
                ChatMessage("system", prompt),
                ChatMessage("user", "Propón la rutina."),
            ],
            (PROPOSE_ROUTINE_TOOL,),
        )
    except RuntimeError:
        # Sin respuesta válida el servidor completa la rutina.
        return ()
    return reply.tool_calls


def _complete(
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


def _name(criteria: RecommendationCriteria, groups: Sequence[str]) -> str:
    # Lo escribe el servidor para que no lleve datos de salud.
    labels = ", ".join(_group_label(g) for g in groups)
    return f"{_OBJECTIVE_LABELS[criteria.objective]}: {labels}"[:MAX_NAME_LENGTH]


def _group_label(group: str) -> str:
    return _GROUP_LABELS.get(group, group)


def _with_notice(content: str, injured: bool) -> str:
    return f"{PROFESSIONAL_NOTICE}\n\n{content}" if injured else content
