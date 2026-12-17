"""Cómo se describe y se aplica cada cambio, sin guardar nada todavía."""

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import Any

from app.domain.data_model.training import WEEKDAYS, RoutineDetail
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.wording import (
    day_label,
    describe_exercise,
    describe_routine,
    normalize_text,
)
from app.services.data_model.chat_message import ToolCall
from app.services.model.invalid_change import InvalidChange
from app.services.routine_changes.arguments import (
    keep_current,
    locate_exercise,
    locate_routine,
    parse_day,
    parse_exercise,
    parse_exercise_list,
    parse_name,
    routine_at,
)
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    DELETE_ROUTINE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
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


def _check_exercises(
    reader: TrainingReader,
    tool_name: str,
    arguments: Mapping[str, Any],
    avoided_joints: Sequence[str],
) -> None:
    if tool_name == SAVE_ROUTINE:
        exercises = parse_exercise_list(arguments.get("exercises"))
    elif tool_name in (SAVE_EXERCISE, EDIT_EXERCISE):
        exercises = (parse_exercise(arguments),)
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


def _plan_save_routine(reader, arguments, today_weekday):
    weekday = parse_day(arguments, "day", today_weekday)
    name = parse_name(arguments, "name")
    exercises = parse_exercise_list(arguments.get("exercises"))
    replace = arguments.get("replace", False)
    if replace is None:
        replace = False
    if not isinstance(replace, bool):
        raise InvalidChange("replace debe ser verdadero o falso")
    routine = RoutineDetail(weekday, name, exercises)
    occupying = routine_at(reader.get_routines(), weekday)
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
    routine = locate_routine(routines, arguments, today_weekday)
    name = parse_name(arguments, "name")
    new_weekday = parse_day(arguments, "day", today_weekday)
    if new_weekday != routine.weekday:
        occupying = routine_at(routines, new_weekday)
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
    routine = locate_routine(reader.get_routines(), arguments, today_weekday)
    description = f"Eliminar la rutina {describe_routine(routine)}"
    return description, lambda writer: writer.delete_routine(routine.weekday)


def _plan_save_exercise(reader, arguments, today_weekday):
    routine = locate_routine(reader.get_routines(), arguments, today_weekday)
    exercise = parse_exercise(arguments)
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
    routine = locate_routine(reader.get_routines(), arguments, today_weekday)
    position, current = locate_exercise(routine, arguments)
    exercise = parse_exercise(keep_current(arguments, current))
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
    routine = locate_routine(reader.get_routines(), arguments, today_weekday)
    position, current = locate_exercise(routine, arguments)
    description = (
        f"Eliminar de la rutina «{routine.name}» del "
        f"{day_label(routine.weekday)} el ejercicio "
        f"{describe_exercise(current)}"
    )
    return description, lambda writer: writer.delete_exercise(
        routine.weekday, position
    )


_PLANS = {
    SAVE_ROUTINE: _plan_save_routine,
    EDIT_ROUTINE: _plan_edit_routine,
    DELETE_ROUTINE: _plan_delete_routine,
    SAVE_EXERCISE: _plan_save_exercise,
    EDIT_EXERCISE: _plan_edit_exercise,
    DELETE_EXERCISE: _plan_delete_exercise,
}
