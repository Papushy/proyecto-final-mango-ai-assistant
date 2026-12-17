import json
import unicodedata
from collections.abc import Mapping, Sequence
from datetime import date
from itertools import zip_longest
from typing import Any

from app.domain.data_model.training import (
    CatalogExerciseSummary,
    CatalogFilters,
)
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.weight_guide import suggested_weight
from app.domain.wording import TODAY
from app.services.data_model.chat_message import ToolCall
from app.services.data_model.model_reply import ToolDefinition, ToolResult
from app.services.routine_changes import (
    DELETE_EXERCISE,
    DELETE_ROUTINE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
    WEEKDAYS,
    WRITE_TOOLS,
    handle_change,
)

GET_ROUTINE_FOR_DAY = "get_routine_for_day"
GET_CATALOG_EXERCISES = "get_catalog_exercises"
# Uno por cada grupo muscular del catálogo: con menos, el corte deja grupos fuera.
MAX_CATALOG_RESULTS = 13


def weekday_for(day: date) -> str:
    return WEEKDAYS[day.weekday()]


def build_tools(
    filters: CatalogFilters,
) -> tuple[ToolDefinition, ...]:
    routine_tool = ToolDefinition(
        GET_ROUTINE_FOR_DAY,
        "Consulta la rutina guardada de un día de la semana, con sus "
        "ejercicios, series, repeticiones y peso.",
        {
            "type": "object",
            "properties": {
                "day": {
                    "type": "string",
                    "enum": [TODAY, *WEEKDAYS],
                    "description": "Día de la semana que se consulta, u hoy.",
                }
            },
            "required": ["day"],
        },
    )
    catalog_tool = ToolDefinition(
        GET_CATALOG_EXERCISES,
        "Consulta ejercicios del catálogo para recomendarlos.",
        {
            "type": "object",
            "properties": {
                "muscle_group": {
                    "type": "string",
                    "enum": list(filters.muscle_groups),
                    "description": "Grupo muscular principal.",
                },
                "equipment": {
                    "type": "string",
                    "enum": list(filters.equipment),
                    "description": "Material disponible.",
                },
                "level": {
                    "type": "string",
                    "enum": list(filters.levels),
                    "description": "Nivel del ejercicio.",
                },
                "excluded_joints": {
                    "type": "array",
                    "items": {"type": "string", "enum": list(filters.joints)},
                    "description": (
                        "Articulaciones a evitar, por ejemplo si hay dolor."
                    ),
                },
            },
        },
    )
    return routine_tool, catalog_tool, *_build_write_tools()


def _build_write_tools() -> tuple[ToolDefinition, ...]:
    routine_reference = {
        "type": "string",
        "description": (
            "Rutina: un día de la semana, hoy o el nombre de la rutina."
        ),
    }
    day = {
        "type": "string",
        "enum": [TODAY, *WEEKDAYS],
        "description": "Día de la semana, u hoy.",
    }
    name = {"type": "string", "maxLength": 100}
    only_if_asked = " Omítelo si el usuario no lo pidió ni lo dijo."
    sets = {
        "type": "integer",
        "minimum": 1,
        "description": "Series." + only_if_asked,
    }
    reps = {
        "type": "integer",
        "minimum": 1,
        "description": "Repeticiones." + only_if_asked,
    }
    weight = {
        "type": ["number", "null"],
        "minimum": 0,
        "description": "Peso en kg, o null si no lleva peso." + only_if_asked,
    }
    exercise_values = {
        "name": {**name, "description": "Nombre del ejercicio."},
        "sets": sets,
        "reps": reps,
        "weight_kg": weight,
    }
    exercise_reference = {
        "type": "string",
        "description": "Nombre de un ejercicio de esa rutina.",
    }
    exercise_position = {
        "type": "integer",
        "minimum": 1,
        "description": (
            "Posición del ejercicio en la rutina, desde 1, cuando el nombre "
            "no basta o hay varios con el mismo nombre."
        ),
    }
    confirmation_note = (
        " Primero se propone al usuario y no se guarda hasta que confirme; "
        "tras la confirmación, vuelve a llamar con los mismos argumentos."
    )
    return (
        ToolDefinition(
            SAVE_ROUTINE,
            "Guarda una rutina con sus ejercicios en un día de la semana."
            + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "day": day,
                    "name": {**name, "description": "Nombre de la rutina."},
                    "exercises": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 20,
                        "items": {
                            "type": "object",
                            "properties": exercise_values,
                            "required": ["name"],
                        },
                    },
                    "replace": {
                        "type": "boolean",
                        "description": (
                            "Solo si el usuario eligió reemplazar la rutina "
                            "que ya ocupa ese día."
                        ),
                    },
                },
                "required": ["day", "name", "exercises"],
            },
        ),
        ToolDefinition(
            EDIT_ROUTINE,
            "Cambia el nombre y el día de una rutina guardada." + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "routine": routine_reference,
                    "name": {**name, "description": "Nombre nuevo."},
                    "day": {**day, "description": "Día nuevo, u hoy."},
                },
                "required": ["routine", "name", "day"],
            },
        ),
        ToolDefinition(
            DELETE_ROUTINE,
            "Elimina una rutina guardada con sus ejercicios." + confirmation_note,
            {
                "type": "object",
                "properties": {"routine": routine_reference},
                "required": ["routine"],
            },
        ),
        ToolDefinition(
            SAVE_EXERCISE,
            "Guarda un ejercicio al final de una rutina guardada."
            + confirmation_note,
            {
                "type": "object",
                "properties": {"routine": routine_reference, **exercise_values},
                "required": ["routine", "name"],
            },
        ),
        ToolDefinition(
            EDIT_EXERCISE,
            "Cambia un ejercicio de una rutina guardada; da solo los valores "
            "que cambian." + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "routine": routine_reference,
                    "exercise": exercise_reference,
                    "position": exercise_position,
                    **exercise_values,
                },
                "required": ["routine", "exercise", "name"],
            },
        ),
        ToolDefinition(
            DELETE_EXERCISE,
            "Elimina un ejercicio de una rutina guardada." + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "routine": routine_reference,
                    "exercise": exercise_reference,
                    "position": exercise_position,
                },
                "required": ["routine", "exercise"],
            },
        ),
    )


def call_tool(
    reader: TrainingReader,
    writer: TrainingWriter,
    call: ToolCall,
    today: date,
    confirmation: str | None,
    avoided_joints: Sequence[str] = (),
    suggest_weight: bool = False,
) -> ToolResult:
    # Los errores no repiten los valores recibidos: pueden revelar datos de salud.
    if call.name in WRITE_TOOLS:
        return handle_change(
            reader, writer, call, today, confirmation, avoided_joints
        )
    if call.name not in (GET_ROUTINE_FOR_DAY, GET_CATALOG_EXERCISES):
        return _error_result("Función desconocida")
    if not isinstance(call.arguments, Mapping):
        return _error_result("Los argumentos deben ser un objeto")
    if call.name == GET_ROUTINE_FOR_DAY:
        return _call_routine_for_day(reader, call.arguments, today)
    return _call_catalog_exercises(
        reader, call.arguments, avoided_joints, suggest_weight
    )


def _call_routine_for_day(
    reader: TrainingReader, arguments: Mapping[str, Any], today: date
) -> ToolResult:
    day = arguments.get("day")
    if isinstance(day, str):
        day = _normalize_value(day)
    allowed = (TODAY, *WEEKDAYS)
    if day not in allowed:
        return _error_result(
            f"Falta day o no es válido; admitidos: {', '.join(allowed)}"
        )
    weekday = weekday_for(today) if day == TODAY else day
    routine = reader.get_routine_for_weekday(weekday)
    detail = None
    if routine is not None:
        detail = {
            "nombre": routine.name,
            "ejercicios": [
                {
                    "nombre": exercise.name,
                    "series": exercise.sets,
                    "repeticiones": exercise.reps,
                    "peso_kg": exercise.weight_kg,
                }
                for exercise in routine.exercises
            ],
        }
    return _to_result({"dia": weekday, "rutina": detail})


def _call_catalog_exercises(
    reader: TrainingReader,
    arguments: Mapping[str, Any],
    avoided_joints: Sequence[str],
    suggest_weight: bool,
) -> ToolResult:
    filters: dict[str, str | None] = {}
    for filter_name in ("muscle_group", "equipment", "level"):
        value = arguments.get(filter_name)
        if value is not None and not isinstance(value, str):
            return _error_result(f"{filter_name} debe ser una cadena")
        filters[filter_name] = _normalize_value(value or "") or None

    joints = arguments.get("excluded_joints")
    # Solo null y la cadena vacía equivalen a no evitar nada, no 0 ni False.
    if joints is None or joints == "":
        joints = ()
    elif isinstance(joints, str):
        joints = (joints,)
    if not isinstance(joints, (list, tuple)) or not all(
        isinstance(joint, str) for joint in joints
    ):
        return _error_result("excluded_joints debe ser una lista de cadenas")
    excluded_joints = tuple(_normalize_value(joint) for joint in joints if joint)
    # Las que dijo el usuario se excluyen aunque el modelo las omita.
    excluded_joints = tuple(dict.fromkeys((*excluded_joints, *avoided_joints)))

    try:
        exercises = reader.get_catalog_exercises(
            **filters, excluded_joints=excluded_joints
        )
    except ValueError as error:
        return _error_result(str(error))
    return _to_result(
        {
            "total": len(exercises),
            "ejercicios": [
                {
                    "nombre": exercise.name,
                    "grupo_principal": exercise.primary_muscle_group,
                    "material": exercise.equipment,
                    "nivel": exercise.level,
                    "articulaciones": list(exercise.joints),
                    **(
                        {
                            "peso_kg_orientativo": {
                                nivel: suggested_weight(
                                    exercise.primary_muscle_group,
                                    exercise.equipment,
                                    nivel,
                                )
                                for nivel in (
                                    "principiante",
                                    "intermedio",
                                    "avanzado",
                                )
                            }
                        }
                        if suggest_weight
                        else {}
                    ),
                }
                for exercise in _mix_muscle_groups(exercises)[:MAX_CATALOG_RESULTS]
            ],
        },
        avoids_joints=bool(excluded_joints),
    )


def _normalize_value(value: str) -> str:
    # El vocabulario va en minúsculas y sin tildes; la ñ pasa a n (muneca).
    decomposed = unicodedata.normalize("NFD", value.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _mix_muscle_groups(
    exercises: Sequence[CatalogExerciseSummary],
) -> list[CatalogExerciseSummary]:
    # El catálogo viene ordenado por grupo: cortarlo tal cual dejaría grupos fuera.
    by_group: dict[str, list[CatalogExerciseSummary]] = {}
    for exercise in exercises:
        by_group.setdefault(exercise.primary_muscle_group, []).append(exercise)
    return [e for row in zip_longest(*by_group.values()) for e in row if e]


def _to_result(
    payload: Mapping[str, Any], *, avoids_joints: bool = False
) -> ToolResult:
    return ToolResult(json.dumps(payload, ensure_ascii=False), avoids_joints)


def _error_result(message: str) -> ToolResult:
    return _to_result({"error": message})
