"""Cambios pedidos sobre una rutina guardada, preguntados uno a uno.

El modelo propone los cambios; nada se guarda hasta que el usuario responde a la
pregunta de cada uno, y el servidor los aplica sin volver a llamar al modelo. Al
adaptar, primero se enseña la rutina ajustada y se pregunta si queda fija.
"""

from collections.abc import Sequence
from datetime import date

from app.domain.data_model.training import WEEKDAYS, RoutineDetail
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.wording import (
    MUSCLE_LABELS,
    day_label,
    describe_exercise,
    describe_load,
    normalize_text,
)
from app.services.data_model.chat_flow import ChatFlow, RoutineChange
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.model.invalid_change import InvalidChange
from app.services.routine_changes.apply import (
    STORE_ERRORS,
    log_applied,
    store_error_message,
)
from app.services.routine_changes.arguments import normalize_change
from app.services.routine_changes.confirmation import APPLIED_PREFIX
from app.services.routine_changes.plans import plan_change
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
)
from app.services.routine_review.adjustment import offer, unsafe_removals
from app.services.routine_review.scope import REVIEWED_TOOLS, SKIPPED, tools_for

KEPT = "De acuerdo, tu rutina guardada queda como estaba."
MAX_CHANGES = 10
QUESTION = "¿Quieres hacer el cambio?"
DISCARDED = "Cambio descartado."
NOT_APPLIED = "No se ha guardado nada: ese cambio ya no se puede aplicar."
FINISHED = "No quedan más cambios."


def open_review(
    reader: TrainingReader,
    calls: Sequence[ToolCall],
    today: date,
    flow: ChatFlow,
    avoided_joints: Sequence[str] = (),
) -> ChatMessage | None:
    """La primera pregunta, o None si ningún cambio se puede preparar.

    Al adaptar, la pregunta es si la versión ajustada queda fija.
    """
    if flow.intent == "adapt" and avoided_joints:
        # Lo que carga lo que se quiere evitar sale también de la versión de hoy.
        calls = (*calls, *unsafe_removals(reader, flow, avoided_joints))
    routines = reader.get_routines()
    changes: list[ToolCall] = []
    targets: set[tuple[str, int]] = set()
    skipped = False
    for call in calls:
        if call.name not in tools_for(flow):
            skipped = True
            continue
        try:
            change = normalize_change(routines, call, today, flow.day)
            plan_change(reader, change, today, avoided_joints)
        except InvalidChange:
            skipped = True
            continue
        if _changes_nothing(routines, change):
            continue
        # Un solo cambio por ejercicio: el segundo ya no encontraría el suyo.
        if "position" in change.arguments and change.name != SAVE_EXERCISE:
            target = (change.arguments["routine"], change.arguments["position"])
            if target in targets:
                continue
            targets.add(target)
        changes.append(change)
    if not changes:
        return None
    changes.sort(key=_order)
    pending = tuple(
        RoutineChange(c.name, c.arguments) for c in changes[:MAX_CHANGES]
    )
    skipped = skipped or len(changes) > MAX_CHANGES
    if flow.intent == "adapt":
        return offer(routines, flow, pending, skipped)
    return _ask(reader, today, flow, pending, [SKIPPED] if skipped else [])


def decide_change(
    reader: TrainingReader,
    writer: TrainingWriter,
    today: date,
    flow: ChatFlow,
    accept: bool,
) -> ChatMessage:
    """Aplica o descarta el primer cambio y pregunta por el siguiente.

    En "offer" no aplica nada: empieza la revisión o deja la rutina como estaba.
    """
    if flow.step == "offer":
        if not accept:
            return ChatMessage("assistant", KEPT)
        return _ask(reader, today, flow, flow.changes, [])
    change, *rest = flow.changes
    if accept:
        outcome = _apply(reader, writer, today, change)
    else:
        outcome = DISCARDED
    return _ask(reader, today, flow, tuple(rest), [outcome])


def _apply(
    reader: TrainingReader,
    writer: TrainingWriter,
    today: date,
    change: RoutineChange,
) -> str:
    if change.tool not in REVIEWED_TOOLS:
        return NOT_APPLIED
    try:
        description, apply_change = plan_change(
            reader, ToolCall(change.tool, change.arguments), today
        )
        apply_change(writer)
    except InvalidChange:
        return NOT_APPLIED
    except STORE_ERRORS as error:
        return store_error_message(error).split(". Pregunta")[0] + "."
    log_applied(change.tool)
    return f"{APPLIED_PREFIX}\n{description}"


def _ask(
    reader: TrainingReader,
    today: date,
    flow: ChatFlow,
    changes: tuple[RoutineChange, ...],
    notices: list[str],
) -> ChatMessage:
    """Pregunta por el primer cambio que aún se puede aplicar."""
    while changes:
        try:
            question = _question(reader, today, changes[0])
        except InvalidChange:
            changes = changes[1:]
            if SKIPPED not in notices:
                notices.append(SKIPPED)
            continue
        return ChatMessage(
            "assistant",
            "\n\n".join([*notices, question]),
            flow=ChatFlow(flow.intent, "review", flow.day, changes=changes),
        )
    return ChatMessage("assistant", "\n\n".join([*notices, FINISHED]))


def _question(
    reader: TrainingReader, today: date, change: RoutineChange
) -> str:
    call = ToolCall(change.tool, change.arguments)
    if call.name not in REVIEWED_TOOLS:
        raise InvalidChange("Función desconocida")
    plan_change(reader, call, today)
    arguments = call.arguments
    weekday = arguments.get("routine")
    routine = (
        reader.get_routine_for_weekday(weekday) if weekday in WEEKDAYS else None
    )
    if routine is None:
        raise InvalidChange("La rutina no existe")
    where = f"la rutina del {day_label(weekday)} {_muscles(reader, routine)}"
    if call.name == EDIT_ROUTINE:
        new_day = normalize_text(arguments["day"])
        new_day = WEEKDAYS[today.weekday()] if new_day == "hoy" else new_day
        sentence = (
            f"Vas a cambiar la rutina «{routine.name}» del "
            f"{day_label(weekday)} por «{arguments['name'].strip()}» del "
            f"{day_label(new_day)}."
        )
    elif call.name == SAVE_EXERCISE:
        sentence = f"Vas a añadir a {where}: {_describe(arguments)}."
    else:
        current = describe_exercise(
            routine.exercises[arguments["position"] - 1]
        )
        if call.name == DELETE_EXERCISE:
            sentence = f"Vas a quitar de {where}: {current}."
        else:
            sentence = (
                f"Vas a cambiar en {where}: {current} por "
                f"{_describe(arguments)}."
            )
    return f"{sentence} {QUESTION}"


def _describe(arguments) -> str:
    weight = arguments.get("weight_kg")
    load = describe_load(arguments.get("sets"), arguments.get("reps"), weight)
    return f"{arguments['name'].strip()}: {load}"


def _muscles(reader: TrainingReader, routine: RoutineDetail) -> str:
    """Los músculos de la rutina según el catálogo; si no constan, su nombre."""
    groups = {
        normalize_text(exercise.name): exercise.primary_muscle_group
        for exercise in reader.get_catalog_exercises(
            muscle_group=None, equipment=None, level=None, excluded_joints=()
        )
    }
    found = list(
        dict.fromkeys(
            MUSCLE_LABELS.get(group, group)
            for exercise in routine.exercises
            if (group := groups.get(normalize_text(exercise.name)))
        )
    )
    if not found:
        return f"«{routine.name}»"
    if len(found) == 1:
        return f"de {found[0]}"
    return f"de {', '.join(found[:-1])} y {found[-1]}"


def _changes_nothing(
    routines: Sequence[RoutineDetail], change: ToolCall
) -> bool:
    arguments = change.arguments
    routine = next(r for r in routines if r.weekday == arguments["routine"])
    if change.name == EDIT_ROUTINE:
        return (
            arguments["name"].strip() == routine.name
            and normalize_text(arguments["day"]) == routine.weekday
        )
    if change.name != EDIT_EXERCISE:
        return False
    current = routine.exercises[arguments["position"] - 1]
    return (
        arguments["name"].strip(),
        arguments.get("sets"),
        arguments.get("reps"),
        arguments.get("weight_kg"),
    ) == (current.name, current.sets, current.reps, current.weight_kg)


def _order(change: ToolCall) -> tuple[int, int]:
    position = 0
    if change.name == DELETE_EXERCISE:
        position = -change.arguments["position"]
    return REVIEWED_TOOLS.index(change.name), position
