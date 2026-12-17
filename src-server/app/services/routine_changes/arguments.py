"""Lectura de los argumentos del modelo y localización de rutinas y ejercicios."""

import re
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from app.domain.data_model.training import WEEKDAYS, RoutineDetail, RoutineExercise
from app.domain.load_policy import LOAD_FIELDS
from app.domain.routine_rules import MAX_NAME_LENGTH, MAX_ROUTINE_EXERCISES
from app.domain.wording import TODAY, day_label, normalize_text
from app.services.data_model.chat_message import ToolCall
from app.services.model.invalid_change import InvalidChange
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
)

_NUMERIC_ARGUMENTS = ("sets", "reps", "weight_kg", "position")
_NOT_GIVEN = ("", "none", "null")


def normalize_change(
    routines: Sequence[RoutineDetail],
    call: ToolCall,
    today: date,
    weekday: str | None,
) -> ToolCall:
    """Fija la rutina y la posición, y completa lo que el modelo no dio.

    `weekday` es la rutina del flujo abierto y manda sobre la que diga el
    modelo. Lanza InvalidChange si la rutina o el ejercicio no existen.
    """
    today_weekday = WEEKDAYS[today.weekday()]
    if not isinstance(call.arguments, Mapping):
        raise InvalidChange("Los argumentos deben ser un objeto")
    # Un modelo local manda a veces "None" o los números como texto.
    arguments = {
        key: as_number(value) if key in _NUMERIC_ARGUMENTS else value
        for key, value in call.arguments.items()
        if not (isinstance(value, str) and value.strip().lower() in _NOT_GIVEN)
        and value is not None
    }
    if weekday is not None:
        arguments["routine"] = weekday
    routine = locate_routine(routines, arguments, today_weekday)
    arguments["routine"] = routine.weekday
    if call.name == EDIT_ROUTINE:
        arguments.setdefault("name", routine.name)
        arguments.setdefault("day", routine.weekday)
    elif call.name in (EDIT_EXERCISE, DELETE_EXERCISE):
        position, current = locate_exercise(routine, arguments)
        arguments.update(exercise=current.name, position=position)
        if call.name == EDIT_EXERCISE:
            arguments = keep_current(arguments, current)
    return ToolCall(call.name, arguments)


def keep_current(
    arguments: Mapping[str, Any], current: RoutineExercise
) -> dict[str, Any]:
    """Completa lo que no se dio. Un ejercicio sustituido empieza vacío."""
    completed = {"name": current.name, **arguments}
    name = completed["name"]
    if isinstance(name, str) and normalize_text(name) == normalize_text(
        current.name
    ):
        for key in LOAD_FIELDS:
            completed.setdefault(key, getattr(current, key))
    return completed


def as_number(value: Any) -> Any:
    if isinstance(value, str):
        text = value.strip().replace(",", ".")
        if re.fullmatch(r"\d+", text):
            return int(text)
        if re.fullmatch(r"\d+\.\d+", text):
            return float(text)
    return value


def routine_at(
    routines: Sequence[RoutineDetail], weekday: str
) -> RoutineDetail | None:
    return next((r for r in routines if r.weekday == weekday), None)


def locate_routine(
    routines: Sequence[RoutineDetail],
    arguments: Mapping[str, Any],
    today_weekday: str,
) -> RoutineDetail:
    reference = _parse_text(arguments, "routine")
    normalized = normalize_text(reference)
    # Un nombre igual a un día de la semana se interpreta como día.
    if normalized == TODAY:
        normalized = today_weekday
    if normalized in WEEKDAYS:
        found = routine_at(routines, normalized)
        matches = [found] if found is not None else []
    else:
        matches = [r for r in routines if normalize_text(r.name) == normalized]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise InvalidChange(
            "La rutina no existe. Rutinas guardadas: "
            f"{_list_routines(routines)}. No propongas nada: pregunta al "
            "usuario cuál quiere"
        )
    raise InvalidChange(
        "Hay más de una rutina con ese nombre: "
        f"{_list_routines(matches)}. No propongas nada: pregunta al usuario "
        "cuál quiere (puedes indicarla por su día)"
    )


def _optional_positive_int(arguments: Mapping[str, Any], key: str) -> int | None:
    if key not in arguments or arguments[key] is None:
        return None
    return _parse_positive_int(arguments, key)


def locate_exercise(
    routine: RoutineDetail, arguments: Mapping[str, Any]
) -> tuple[int, RoutineExercise]:
    numbered = list(enumerate(routine.exercises, start=1))
    position_arg = _optional_positive_int(arguments, "position")
    reference = normalize_text(_parse_text(arguments, "exercise"))
    if position_arg is not None:
        if not 1 <= position_arg <= len(routine.exercises):
            names = ", ".join(f"{position}. {e.name}" for position, e in numbered)
            raise InvalidChange(
                f"No hay ejercicio en la posición {position_arg}. Ejercicios: "
                f"{names}. No propongas nada: pregunta al usuario cuál quiere"
            )
        exercise = routine.exercises[position_arg - 1]
        if normalize_text(exercise.name) != reference:
            raise InvalidChange(
                f"En la posición {position_arg} está «{exercise.name}», que no "
                "coincide con el nombre indicado. No propongas nada: pregunta "
                "al usuario cuál quiere"
            )
        return position_arg, exercise
    matches = [
        (position, e) for position, e in numbered if normalize_text(e.name) == reference
    ]
    if not matches:
        matches = [
            (position, e)
            for position, e in numbered
            if reference in normalize_text(e.name)
        ]
    if len(matches) == 1:
        return matches[0]
    names = ", ".join(f"{position}. {e.name}" for position, e in (matches or numbered))
    if not matches:
        raise InvalidChange(
            f"El ejercicio no está en la rutina. Ejercicios: {names}. No "
            "propongas nada: pregunta al usuario cuál quiere"
        )
    raise InvalidChange(
        f"Hay más de un ejercicio con ese nombre: {names}. No propongas "
        "nada: pregunta al usuario cuál quiere"
    )


def _list_routines(routines: Sequence[RoutineDetail]) -> str:
    if not routines:
        return "ninguna"
    return ", ".join(f"{day_label(r.weekday)}: «{r.name}»" for r in routines)


def parse_day(
    arguments: Mapping[str, Any], key: str, today_weekday: str
) -> str:
    value = arguments.get(key)
    if isinstance(value, str):
        value = normalize_text(value)
    if value == TODAY:
        return today_weekday
    if value not in WEEKDAYS:
        raise InvalidChange(
            f"Falta {key} o no es válido; admitidos: "
            f"{', '.join((TODAY, *WEEKDAYS))}"
        )
    return value


def _parse_text(arguments: Mapping[str, Any], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InvalidChange(f"Falta {key} o no es un texto")
    if len(value.strip()) > MAX_NAME_LENGTH:
        raise InvalidChange(
            f"{key} no puede pasar de {MAX_NAME_LENGTH} caracteres"
        )
    return value.strip()


def parse_name(arguments: Mapping[str, Any], key: str) -> str:
    return _parse_text(arguments, key)


def _parse_positive_int(arguments: Mapping[str, Any], key: str) -> int:
    value = arguments.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidChange(f"{key} debe ser un entero mayor que cero")
    return value


def parse_exercise(arguments: Mapping[str, Any]) -> RoutineExercise:
    weight = arguments.get("weight_kg")
    if weight is not None and (
        isinstance(weight, bool)
        or not isinstance(weight, (int, float))
        or not weight >= 0
        or weight == float("inf")
    ):
        raise InvalidChange("weight_kg debe ser nulo o un número no negativo")
    return RoutineExercise(
        parse_name(arguments, "name"),
        _optional_positive_int(arguments, "sets"),
        _optional_positive_int(arguments, "reps"),
        weight,
    )


def parse_exercise_list(value: Any) -> tuple[RoutineExercise, ...]:
    if not isinstance(value, (list, tuple)) or not value:
        raise InvalidChange("exercises debe ser una lista de ejercicios")
    if len(value) > MAX_ROUTINE_EXERCISES:
        raise InvalidChange(
            f"exercises admite como mucho {MAX_ROUTINE_EXERCISES} ejercicios"
        )
    exercises = []
    for item in value:
        if not isinstance(item, Mapping):
            raise InvalidChange("Cada ejercicio debe ser un objeto")
        exercises.append(parse_exercise(item))
    return tuple(exercises)
