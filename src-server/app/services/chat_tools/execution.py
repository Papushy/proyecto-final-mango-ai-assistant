"""Ejecución de las funciones que llama el modelo."""

import json
import unicodedata
from collections.abc import Mapping, Sequence
from datetime import date
from itertools import zip_longest
from typing import Any

from app.domain.data_model.training import WEEKDAYS, CatalogExerciseSummary
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.weight_guide import suggested_weight
from app.domain.wording import TODAY
from app.services.chat_tools.definitions import (
    GET_CATALOG_EXERCISES,
    GET_ROUTINE_FOR_DAY,
)
from app.services.data_model.chat_message import ToolCall
from app.services.data_model.model_reply import ToolResult
from app.services.routine_changes.apply import handle_change
from app.services.routine_changes.tool_names import WRITE_TOOLS

# Uno por cada grupo muscular del catálogo: con menos, el corte deja grupos fuera.
MAX_CATALOG_RESULTS = 13


def weekday_for(day: date) -> str:
    return WEEKDAYS[day.weekday()]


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
