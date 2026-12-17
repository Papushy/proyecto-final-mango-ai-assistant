"""Ajuste temporal: la rutina ajustada para hoy, sin guardar."""

from collections.abc import Sequence

from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.domain.model.training_reader import TrainingReader
from app.domain.wording import day_label, describe_exercise, normalize_text
from app.services.data_model.chat_flow import ChatFlow, RoutineChange
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.routine_changes.tool_names import DELETE_EXERCISE, SAVE_EXERCISE
from app.services.routine_review.scope import SKIPPED

PERMANENT_QUESTION = (
    "La rutina guardada no ha cambiado. ¿Quieres modificarla de forma "
    "permanente?"
)


def offer(
    routines: Sequence[RoutineDetail],
    flow: ChatFlow,
    changes: tuple[RoutineChange, ...],
    skipped: bool,
) -> ChatMessage:
    weekday = changes[0].arguments["routine"]
    routine = next(r for r in routines if r.weekday == weekday)
    exercises = "".join(
        f"\n- {describe_exercise(e)}" for e in _adjusted(routine, changes)
    )
    lines = [SKIPPED] if skipped else []
    lines.append(
        f"Tu rutina «{routine.name}» del {day_label(weekday)}, ajustada para "
        f"hoy:{exercises or ' sin ejercicios'}"
    )
    lines.append(PERMANENT_QUESTION)
    return ChatMessage(
        "assistant",
        "\n\n".join(lines),
        flow=ChatFlow(flow.intent, "offer", weekday, changes=changes),
    )


def _adjusted(
    routine: RoutineDetail, changes: Sequence[RoutineChange]
) -> list[RoutineExercise]:
    # El orden de `changes` (editar, borrar de atrás adelante y añadir) permite
    # aplicarlos seguidos por posición.
    exercises = list(routine.exercises)
    for change in changes:
        arguments = change.arguments
        if change.tool == DELETE_EXERCISE:
            del exercises[arguments["position"] - 1]
            continue
        exercise = RoutineExercise(
            arguments["name"].strip(),
            arguments.get("sets"),
            arguments.get("reps"),
            arguments.get("weight_kg"),
        )
        if change.tool == SAVE_EXERCISE:
            exercises.append(exercise)
        else:
            exercises[arguments["position"] - 1] = exercise
    return exercises


def unsafe_removals(
    reader: TrainingReader, flow: ChatFlow, avoided_joints: Sequence[str]
) -> list[ToolCall]:
    routine = reader.get_routine_for_weekday(flow.day) if flow.day else None
    if routine is None:
        return []
    catalog, allowed = (
        {
            normalize_text(e.name)
            for e in reader.get_catalog_exercises(
                muscle_group=None,
                equipment=None,
                level=None,
                excluded_joints=joints,
            )
        }
        for joints in ((), avoided_joints)
    )
    return [
        ToolCall(
            DELETE_EXERCISE,
            {
                "routine": routine.weekday,
                "exercise": exercise.name,
                "position": position,
            },
        )
        for position, exercise in enumerate(routine.exercises, start=1)
        if normalize_text(exercise.name) in catalog - allowed
    ]
