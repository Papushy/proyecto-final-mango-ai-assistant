"""Cambios pedidos sobre una rutina guardada: ajuste temporal y revisión.

El modelo propone los cambios; nada se guarda hasta que el usuario responde a la
pregunta de cada uno, y el servidor los aplica sin volver a llamar al modelo. Al
adaptar, primero se enseña la rutina ajustada y se pregunta si queda fija.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import date

from app.domain.data_model.training import (
    WEEKDAYS,
    RoutineDetail,
    RoutineExercise,
)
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
from app.services.data_model.model_reply import ToolDefinition
from app.services.model.chat_model import ChatModel
from app.services.routine_changes import (
    APPLIED_PREFIX,
    DELETE_EXERCISE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
    STORE_ERRORS,
    InvalidChange,
    log_applied,
    normalize_change,
    plan_change,
    store_error_message,
)

# En el orden en que se preguntan: borrar de atrás adelante y añadir después no
# mueve las posiciones pendientes, y cambiar el día va al final.
REVIEWED_TOOLS = (EDIT_EXERCISE, DELETE_EXERCISE, SAVE_EXERCISE, EDIT_ROUTINE)
REVIEW_INTENTS = ("modify", "adapt")
PERMANENT_QUESTION = (
    "La rutina guardada no ha cambiado. ¿Quieres modificarla de forma "
    "permanente?"
)
KEPT = "De acuerdo, tu rutina guardada queda como estaba."
ADAPT_PROMPT = (
    "Conviertes en llamadas a funciones los ajustes que el usuario pide para "
    "entrenar hoy con su rutina guardada. Haz una llamada por cada ejercicio "
    "que cambie, todas en la misma respuesta. Sin un ejercicio es "
    "delete_exercise; si pide una versión más suave, edit_exercise con menos "
    "series o repeticiones. Da series, repeticiones o peso solo si el "
    "usuario los pide o ajusta esos datos. Usa los nombres de la rutina. No preguntes ni "
    "pidas confirmación. Si no ha dicho qué ajustar, responde solo: no"
)
# Lo que se le añade al chat cuando no hubo ningún ajuste que preparar.
ADAPT_CHAT_PROMPT = (
    "Si no ha dicho qué ajustar, pregúntalo. No escribas tú la rutina "
    "ajustada ni digas que se ha guardado."
)
MAX_CHANGES = 10
QUESTION = "¿Quieres hacer el cambio?"
DISCARDED = "Cambio descartado."
SKIPPED = "Hay cambios que no he podido preparar."
NOT_APPLIED = "No se ha guardado nada: ese cambio ya no se puede aplicar."
FINISHED = "No quedan más cambios."
# Llamada aparte y corta: con las instrucciones del chat, un modelo local
# pequeño pide confirmación por escrito o deja cambios sin preparar.
EXTRACT_PROMPT = (
    "Conviertes en llamadas a funciones los cambios que el usuario pide sobre "
    "su rutina guardada. Haz una llamada por cada cambio, todas en la misma "
    "respuesta: si pide dos cambios, haz dos llamadas. Sustituir un ejercicio "
    "por otro es una sola llamada a edit_exercise. Añadir un ejercicio es "
    "save_exercise y no quita ni cambia ningún otro. Usa los nombres de la "
    "rutina. No inventes series, repeticiones ni peso: omite los que el "
    "usuario no diga. No preguntes ni pidas confirmación. Si no ha dicho qué cambiar, "
    "responde solo: no"
)
TOOL_DESCRIPTIONS = {
    EDIT_EXERCISE: "Cambia o sustituye un ejercicio de la rutina.",
    DELETE_EXERCISE: "Quita un ejercicio de la rutina.",
    SAVE_EXERCISE: "Añade un ejercicio a la rutina.",
    EDIT_ROUTINE: "Cambia el nombre o el día de la rutina.",
}
CONTEXT_MESSAGES = 4


def request_changes(
    chat_model: ChatModel,
    reader: TrainingReader,
    messages: Sequence[ChatMessage],
    flow: ChatFlow,
    tools: Sequence[ToolDefinition],
) -> tuple[ToolCall, ...]:
    """Los cambios que pide el usuario, como llamadas de escritura."""
    adapting = flow.intent == "adapt"
    routine = reader.get_routine_for_weekday(flow.day) if flow.day else None
    if routine is None:
        return ()
    exercises = "".join(
        f"\n{position}. {describe_exercise(exercise)}"
        for position, exercise in enumerate(routine.exercises, start=1)
    )
    prompt = (
        f"{ADAPT_PROMPT if adapting else EXTRACT_PROMPT}\nRutina guardada del {day_label(routine.weekday)}, "
        f"«{routine.name}»:{exercises}"
    )
    try:
        reply = chat_model.chat(
            [ChatMessage("system", prompt), *messages[-CONTEXT_MESSAGES:]],
            tuple(
                replace(tool, description=TOOL_DESCRIPTIONS[tool.name])
                for tool in tools
                if tool.name in _tools_for(flow)
            ),
        )
    except RuntimeError:
        # Sin respuesta válida el mensaje sigue por el chat normal.
        return ()
    return tuple(c for c in reply.tool_calls if c.name in _tools_for(flow))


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
        calls = (*calls, *_unsafe_removals(reader, flow, avoided_joints))
    routines = reader.get_routines()
    changes: list[ToolCall] = []
    targets: set[tuple[str, int]] = set()
    skipped = False
    for call in calls:
        if call.name not in _tools_for(flow):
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
        return _offer(routines, flow, pending, skipped)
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


def _tools_for(flow: ChatFlow) -> tuple[str, ...]:
    # Un ajuste para hoy no cambia el nombre ni el día de la rutina.
    if flow.intent == "adapt":
        return tuple(t for t in REVIEWED_TOOLS if t != EDIT_ROUTINE)
    return REVIEWED_TOOLS


def _offer(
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


def _unsafe_removals(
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
