"""Lo que el servidor corrige de las llamadas del modelo antes de usarlas."""

import re
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from app.domain.data_model.training import WEEKDAYS, RoutineDetail, RoutineExercise
from app.domain.load_policy import LOAD_FIELDS, requested_fields
from app.domain.wording import TODAY, normalize_text
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.model.invalid_change import InvalidChange
from app.services.routine_changes.arguments import as_number, locate_routine, routine_at
from app.services.routine_changes.confirmation import is_plain_confirmation
from app.services.routine_changes.tool_names import (
    EDIT_EXERCISE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
)

# Sobre texto ya normalizado.
_ADDING = re.compile(r"\b(anad|agreg|incluy|inclui|mete)\w*")
_REPLACING = re.compile(
    r"\b(sustitu|reempla|cambi|quit|elimin|borr|en vez|en lugar)\w*"
)
# «Añade una serie» o «añade 5 kg» cambian un ejercicio, no suman otro.
_ADDING_VALUES = re.compile(
    r"\b(anad|agreg|mete)\w* (\w+ )?(serie|repeticion|rep|kg|kilo|peso)\w*"
)
# Cuántos mensajes del usuario cuentan para saber si pidió cifras.
_LOAD_CONTEXT = 3


def keep_added(
    routines: Sequence[RoutineDetail],
    calls: Sequence[ToolCall],
    message: str,
    today: date,
) -> tuple[ToolCall, ...]:
    """Si el usuario pidió añadir, ninguna llamada quita lo que ya tiene.

    Un modelo local pide a veces cambiar un ejercicio, o reemplazar la rutina,
    cuando solo había que sumar uno.
    """
    text = normalize_text(message)
    if (
        not _ADDING.search(text)
        or _REPLACING.search(text)
        or _ADDING_VALUES.search(text)
    ):
        return tuple(calls)
    return tuple(_as_addition(routines, call, today) for call in calls)


def _as_addition(
    routines: Sequence[RoutineDetail], call: ToolCall, today: date
) -> ToolCall:
    arguments = call.arguments
    if not isinstance(arguments, Mapping):
        return call
    if call.name == EDIT_EXERCISE:
        name, old = arguments.get("name"), arguments.get("exercise")
        if not isinstance(name, str) or not name.strip():
            return call
        if isinstance(old, str) and normalize_text(old) == normalize_text(name):
            return call
        added = {
            key: value
            for key, value in arguments.items()
            if key not in ("exercise", "position")
        }
        # El mismo nombre que ya está en esa posición es un cambio de valores.
        try:
            routine = locate_routine(routines, arguments, WEEKDAYS[today.weekday()])
        except InvalidChange:
            return call
        if any(normalize_text(e.name) == normalize_text(name) for e in routine.exercises):
            return call
        return ToolCall(SAVE_EXERCISE, added)
    if call.name == SAVE_ROUTINE and arguments.get("replace"):
        day = arguments.get("day")
        day = normalize_text(day) if isinstance(day, str) else None
        if day == TODAY:
            day = WEEKDAYS[today.weekday()]
        current = routine_at(routines, day)
        new = arguments.get("exercises")
        if current is None or not isinstance(new, (list, tuple)):
            return call
        kept = {normalize_text(e.name) for e in current.exercises}
        exercises = [
            {
                "name": e.name,
                "sets": e.sets,
                "reps": e.reps,
                "weight_kg": e.weight_kg,
            }
            for e in current.exercises
        ] + [
            item
            for item in new
            if isinstance(item, Mapping)
            and normalize_text(str(item.get("name", ""))) not in kept
        ]
        return ToolCall(SAVE_ROUTINE, {**arguments, "exercises": exercises})
    return call


def allowed_fields(
    messages: Sequence[ChatMessage], beginner: bool = False
) -> frozenset[str]:
    """Un «sí» no cuenta: la propuesta y su confirmación admiten lo mismo."""
    return requested_fields(recent_requests(messages), beginner)


def recent_requests(messages: Sequence[ChatMessage]) -> list[str]:
    return [
        m.content
        for m in messages
        if m.role == "user" and not is_plain_confirmation(m.content)
    ][-_LOAD_CONTEXT:]


def limit_loads(
    routines: Sequence[RoutineDetail],
    call: ToolCall,
    allowed: frozenset[str],
    lighter: bool = False,
) -> ToolCall:
    """Quita de la llamada las cifras que la IA no puede poner.

    Se conservan las que ese ejercicio ya tiene anotadas y, con `lighter`, las
    que las rebajan.
    """
    arguments = call.arguments
    if call.name not in (SAVE_ROUTINE, SAVE_EXERCISE, EDIT_EXERCISE) or (
        not isinstance(arguments, Mapping)
    ):
        return call
    stored: dict[str, list[RoutineExercise]] = {}
    for routine in routines:
        for exercise in routine.exercises:
            stored.setdefault(normalize_text(exercise.name), []).append(exercise)

    def limit(item: Any) -> Any:
        if not isinstance(item, Mapping):
            return item
        known = stored.get(normalize_text(str(item.get("name", ""))), [])

        def keep(key: str, value: Any) -> bool:
            if key not in LOAD_FIELDS or key in allowed:
                return True
            number = as_number(value)
            saved = [getattr(exercise, key) for exercise in known]
            if number in saved and number is not None:
                return True
            return lighter and isinstance(number, (int, float)) and any(
                old is not None and number < old for old in saved
            )

        return {key: value for key, value in item.items() if keep(key, value)}

    if call.name != SAVE_ROUTINE:
        return ToolCall(call.name, limit(arguments))
    exercises = arguments.get("exercises")
    if not isinstance(exercises, (list, tuple)):
        return call
    return ToolCall(
        call.name,
        {**arguments, "exercises": [limit(item) for item in exercises]},
    )
