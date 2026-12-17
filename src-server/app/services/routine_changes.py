import json
import logging
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import Any

from app.domain.data_model.training import (
    WEEKDAYS,
    RoutineDetail,
    RoutineExercise,
)
from app.domain.load_policy import LOAD_FIELDS, requested_fields
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.routine_rules import MAX_NAME_LENGTH, MAX_ROUTINE_EXERCISES
from app.domain.wording import (
    TODAY,
    collapse_spaces,
    day_label,
    describe_exercise,
    describe_routine,
    normalize_text,
)
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolResult
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)

PROPOSAL_PREFIX = "Cambio propuesto (todavía no está guardado):"
PROPOSAL_REQUEST = "Responde sí para confirmarlo o no para cancelarlo."
APPLIED_PREFIX = "Cambio guardado:"
STORE_ERRORS = (
    RoutineDayTakenError,
    RoutineNotFoundError,
    ExerciseNotFoundError,
)
SAVE_ROUTINE = "save_routine"
EDIT_ROUTINE = "edit_routine"
DELETE_ROUTINE = "delete_routine"
SAVE_EXERCISE = "save_exercise"
EDIT_EXERCISE = "edit_exercise"
DELETE_EXERCISE = "delete_exercise"
WRITE_TOOLS = (
    SAVE_ROUTINE,
    EDIT_ROUTINE,
    DELETE_ROUTINE,
    SAVE_EXERCISE,
    EDIT_EXERCISE,
    DELETE_EXERCISE,
)
# Lista cerrada, ya normalizada (ver normalize_text).
CONFIRMATIONS = (
    "si",
    "vale",
    "ok",
    "confirmo",
    "adelante",
    "de acuerdo",
    "hazlo",
    "dale",
    "guardalo",
    "guardala",
    "borralo",
    "borrala",
    "eliminalo",
    "eliminala",
)
# Palabras de cortesía que no cambian lo confirmado.
COURTESIES = ("por favor", "gracias")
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
_NUMERIC_ARGUMENTS = ("sets", "reps", "weight_kg", "position")
_NOT_GIVEN = ("", "none", "null")
_LOGGER = logging.getLogger(__name__)


class InvalidChange(Exception):
    """Argumentos que no cumplen la forma; el mensaje no lleva sus valores."""


def confirmation_for(messages: Sequence[ChatMessage]) -> str | None:
    """Devuelve el mensaje del asistente confirmado por el último del usuario."""
    if len(messages) < 2:
        return None
    last, previous = messages[-1], messages[-2]
    if last.role != "user" or previous.role != "assistant":
        return None
    # Una pregunta no confirma. Se mira el texto sin normalizar: normalize_text
    # borra los signos.
    if "?" in last.content or "¿" in last.content:
        return None
    words = normalize_text(last.content)
    if "no" in words.split():
        return None
    for confirmation in CONFIRMATIONS:
        if words == confirmation or words.startswith(f"{confirmation} "):
            # Sin una propuesta del servidor no hay nada que confirmar.
            if collapse_spaces(PROPOSAL_PREFIX) not in collapse_spaces(
                previous.content
            ):
                return None
            return previous.content
    return None


def is_plain_confirmation(text: str) -> bool:
    """Indica si el mensaje solo confirma, sin pedir nada más."""
    phrases = "|".join((*CONFIRMATIONS, *COURTESIES))
    return (
        "?" not in text
        and "¿" not in text
        and re.fullmatch(
            f"(?:(?:{phrases})(?: |$))+", normalize_text(text)
        )
        is not None
    )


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
            routine = _locate_routine(routines, arguments, WEEKDAYS[today.weekday()])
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
        current = _routine_at(routines, day)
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
            number = _as_number(value)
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


def proposal_text(description: str) -> str:
    return f"{PROPOSAL_PREFIX}\n{description}\n{PROPOSAL_REQUEST}"


def rejected_write_result() -> ToolResult:
    return _error_result(
        "Solo se procesa una función de escritura por mensaje; no se ha "
        "propuesto ni guardado nada con esta llamada"
    )


def handle_change(
    reader: TrainingReader,
    writer: TrainingWriter,
    call: ToolCall,
    today: date,
    confirmation: str | None,
    avoided_joints: Sequence[str] = (),
) -> ToolResult:
    # Los errores no repiten los valores recibidos: pueden revelar datos de salud.
    if not isinstance(call.arguments, Mapping):
        return _error_result("Los argumentos deben ser un objeto")
    try:
        description, apply_change = plan_change(
            reader, call, today, avoided_joints
        )
    except InvalidChange as error:
        return _error_result(str(error))
    confirmed = confirmation is not None and collapse_spaces(
        proposal_text(description)
    ) in collapse_spaces(confirmation)
    if not confirmed:
        return _to_result(
            {
                "estado": "pendiente_de_confirmacion",
                "descripcion": description,
                "instruccion": (
                    "El cambio NO está guardado. El servidor enseña el cambio "
                    "al usuario y le pide confirmación; no digas que se ha "
                    "guardado."
                ),
            },
            proposed_change=description,
        )
    try:
        apply_change(writer)
    except STORE_ERRORS as error:
        return _error_result(store_error_message(error))
    log_applied(call.name)
    return _to_result(
        {"estado": "guardado", "descripcion": description},
        applied_change=description,
    )


def plan_change(
    reader: TrainingReader,
    call: ToolCall,
    today: date,
    avoided_joints: Sequence[str] = (),
) -> tuple[str, Callable[[TrainingWriter], None]]:
    """Describe el cambio y devuelve cómo aplicarlo, sin guardar nada.

    Lanza InvalidChange, sin los valores recibidos, si no se puede preparar.
    """
    arguments = call.arguments
    plan = _PLANS.get(call.name)
    if plan is None:
        raise InvalidChange("Función desconocida")
    if avoided_joints:
        _check_exercises(reader, call.name, arguments, avoided_joints)
    return plan(reader, arguments, WEEKDAYS[today.weekday()])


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
        key: _as_number(value) if key in _NUMERIC_ARGUMENTS else value
        for key, value in call.arguments.items()
        if not (isinstance(value, str) and value.strip().lower() in _NOT_GIVEN)
        and value is not None
    }
    if weekday is not None:
        arguments["routine"] = weekday
    routine = _locate_routine(routines, arguments, today_weekday)
    arguments["routine"] = routine.weekday
    if call.name == EDIT_ROUTINE:
        arguments.setdefault("name", routine.name)
        arguments.setdefault("day", routine.weekday)
    elif call.name in (EDIT_EXERCISE, DELETE_EXERCISE):
        position, current = _locate_exercise(routine, arguments)
        arguments.update(exercise=current.name, position=position)
        if call.name == EDIT_EXERCISE:
            arguments = _keep_current(arguments, current)
    return ToolCall(call.name, arguments)


def _keep_current(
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


def _as_number(value: Any) -> Any:
    if isinstance(value, str):
        text = value.strip().replace(",", ".")
        if re.fullmatch(r"\d+", text):
            return int(text)
        if re.fullmatch(r"\d+\.\d+", text):
            return float(text)
    return value


def log_applied(tool_name: str) -> None:
    _LOGGER.info("Cambio de rutina guardado: %s", tool_name)


def _check_exercises(
    reader: TrainingReader,
    tool_name: str,
    arguments: Mapping[str, Any],
    avoided_joints: Sequence[str],
) -> None:
    if tool_name == SAVE_ROUTINE:
        exercises = _parse_exercise_list(arguments.get("exercises"))
    elif tool_name in (SAVE_EXERCISE, EDIT_EXERCISE):
        exercises = (_parse_exercise(arguments),)
    else:
        return
    allowed = {
        normalize_text(exercise.name)
        for exercise in reader.get_catalog_exercises(
            muscle_group=None,
            equipment=None,
            level=None,
            excluded_joints=avoided_joints,
        )
    }
    if any(normalize_text(e.name) not in allowed for e in exercises):
        raise InvalidChange(
            "No propongas ni guardes eso: algún ejercicio no está en el "
            "catálogo o carga una articulación que el usuario quiere evitar. "
            "Usa solo los ejercicios admitidos"
        )


# Cada plan devuelve la descripción y la acción que la aplica con el escritor.


def _plan_save_routine(reader, arguments, today_weekday):
    weekday = _parse_day(arguments, "day", today_weekday)
    name = _parse_name(arguments, "name")
    exercises = _parse_exercise_list(arguments.get("exercises"))
    replace = arguments.get("replace", False)
    if replace is None:
        replace = False
    if not isinstance(replace, bool):
        raise InvalidChange("replace debe ser verdadero o falso")
    routine = RoutineDetail(weekday, name, exercises)
    occupying = _routine_at(reader.get_routines(), weekday)
    description = f"Guardar la rutina {describe_routine(routine)}"
    if occupying is not None:
        if not replace:
            raise InvalidChange(
                f"El {day_label(weekday)} ya tiene la rutina "
                f"«{occupying.name}». No propongas nada: pregunta al usuario "
                "si quiere reemplazarla (vuelve a llamar con replace "
                "verdadero) o elegir otro día"
            )
        description += (
            f"\nSe eliminará antes la rutina {describe_routine(occupying)}"
        )
    return description, lambda writer: writer.save_routine(
        routine, replace=replace
    )


def _plan_edit_routine(reader, arguments, today_weekday):
    routines = reader.get_routines()
    routine = _locate_routine(routines, arguments, today_weekday)
    name = _parse_name(arguments, "name")
    new_weekday = _parse_day(arguments, "day", today_weekday)
    if new_weekday != routine.weekday:
        occupying = _routine_at(routines, new_weekday)
        if occupying is not None:
            raise InvalidChange(
                f"El {day_label(new_weekday)} ya tiene la rutina "
                f"«{occupying.name}». No propongas nada: pregunta al usuario "
                "qué hacer"
            )
    description = (
        f"Editar la rutina «{routine.name}» del {day_label(routine.weekday)}"
        f"\nAntes: «{routine.name}», {day_label(routine.weekday)}"
        f"\nDespués: «{name}», {day_label(new_weekday)}"
    )
    return description, lambda writer: writer.edit_routine(
        routine.weekday, name=name, new_weekday=new_weekday
    )


def _plan_delete_routine(reader, arguments, today_weekday):
    routine = _locate_routine(reader.get_routines(), arguments, today_weekday)
    description = f"Eliminar la rutina {describe_routine(routine)}"
    return description, lambda writer: writer.delete_routine(routine.weekday)


def _plan_save_exercise(reader, arguments, today_weekday):
    routine = _locate_routine(reader.get_routines(), arguments, today_weekday)
    exercise = _parse_exercise(arguments)
    description = (
        f"Guardar al final de la rutina «{routine.name}» del "
        f"{day_label(routine.weekday)} el ejercicio "
        f"{describe_exercise(exercise)}, que será el ejercicio "
        f"{len(routine.exercises) + 1} de la rutina"
    )
    return description, lambda writer: writer.save_exercise(
        routine.weekday, exercise
    )


def _plan_edit_exercise(reader, arguments, today_weekday):
    routine = _locate_routine(reader.get_routines(), arguments, today_weekday)
    position, current = _locate_exercise(routine, arguments)
    exercise = _parse_exercise(_keep_current(arguments, current))
    description = (
        f"Editar un ejercicio de la rutina «{routine.name}» del "
        f"{day_label(routine.weekday)}"
        f"\nAntes: {describe_exercise(current)}"
        f"\nDespués: {describe_exercise(exercise)}"
    )
    return description, lambda writer: writer.edit_exercise(
        routine.weekday, position, exercise
    )


def _plan_delete_exercise(reader, arguments, today_weekday):
    routine = _locate_routine(reader.get_routines(), arguments, today_weekday)
    position, current = _locate_exercise(routine, arguments)
    description = (
        f"Eliminar de la rutina «{routine.name}» del "
        f"{day_label(routine.weekday)} el ejercicio "
        f"{describe_exercise(current)}"
    )
    return description, lambda writer: writer.delete_exercise(
        routine.weekday, position
    )


def _routine_at(
    routines: Sequence[RoutineDetail], weekday: str
) -> RoutineDetail | None:
    return next((r for r in routines if r.weekday == weekday), None)


def _locate_routine(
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
        found = _routine_at(routines, normalized)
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


def _locate_exercise(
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


def _parse_day(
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


def _parse_name(arguments: Mapping[str, Any], key: str) -> str:
    return _parse_text(arguments, key)


def _parse_positive_int(arguments: Mapping[str, Any], key: str) -> int:
    value = arguments.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidChange(f"{key} debe ser un entero mayor que cero")
    return value


def _parse_exercise(arguments: Mapping[str, Any]) -> RoutineExercise:
    weight = arguments.get("weight_kg")
    if weight is not None and (
        isinstance(weight, bool)
        or not isinstance(weight, (int, float))
        or not weight >= 0
        or weight == float("inf")
    ):
        raise InvalidChange("weight_kg debe ser nulo o un número no negativo")
    return RoutineExercise(
        _parse_name(arguments, "name"),
        _optional_positive_int(arguments, "sets"),
        _optional_positive_int(arguments, "reps"),
        weight,
    )


def _parse_exercise_list(value: Any) -> tuple[RoutineExercise, ...]:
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
        exercises.append(_parse_exercise(item))
    return tuple(exercises)


def store_error_message(error: Exception) -> str:
    if isinstance(error, RoutineDayTakenError):
        reason = "el día ya tiene otra rutina"
    elif isinstance(error, RoutineNotFoundError):
        reason = "la rutina ya no existe"
    else:
        reason = "el ejercicio ya no existe"
    return f"No se ha guardado nada: {reason}. Pregunta al usuario qué hacer"


_PLANS = {
    SAVE_ROUTINE: _plan_save_routine,
    EDIT_ROUTINE: _plan_edit_routine,
    DELETE_ROUTINE: _plan_delete_routine,
    SAVE_EXERCISE: _plan_save_exercise,
    EDIT_EXERCISE: _plan_edit_exercise,
    DELETE_EXERCISE: _plan_delete_exercise,
}


def _to_result(
    payload: Mapping[str, Any],
    *,
    proposed_change: str | None = None,
    applied_change: str | None = None,
) -> ToolResult:
    return ToolResult(
        json.dumps(payload, ensure_ascii=False),
        proposed_change=proposed_change,
        applied_change=applied_change,
    )


def _error_result(message: str) -> ToolResult:
    return _to_result({"error": message})
