"""Flujos del chat: la acción que pide el usuario y lo que necesita para seguir."""

from collections.abc import Sequence
from datetime import date
from typing import get_args

from app.domain.data_model.training import WEEKDAYS
from app.domain.model.training_reader import TrainingReader
from app.domain.wording import MUSCLE_LABELS, TODAY, day_label, normalize_text
from app.services.data_model.chat_flow import ChatFlow, FlowIntent
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolDefinition
from app.services.model.chat_model import ChatModel

OPEN_FLOW = "open_flow"
INTENTS: tuple[str, ...] = get_args(FlowIntent)
# Flujos que actúan sobre una rutina ya guardada.
NEEDS_ROUTINE = ("modify", "delete", "adapt")
LABELS = {
    "recommend": "recomendar o crear una rutina",
    "modify": "modificar una rutina",
    "delete": "eliminar una rutina",
    "adapt": "adaptar una rutina",
}
NO_ROUTINES = "No tienes ninguna rutina guardada."
NO_ROUTINE_THAT_DAY = "Ya no hay ninguna rutina guardada ese día."
FORM_REQUEST = "Elige los datos de la rutina que quieres."

OPEN_FLOW_TOOL = ToolDefinition(
    OPEN_FLOW,
    "Abre el asistente guiado cuando el usuario pide actuar sobre una rutina. "
    "No la uses para preguntas ni para consultar lo guardado.",
    {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": list(INTENTS),
                "description": (
                    "recommend: recomendar o crear una rutina nueva. modify: "
                    "cambiar una rutina guardada de forma permanente, también "
                    "añadirle o quitarle un ejercicio. delete: eliminar la rutina "
                    "entera. adapt: ajustarla solo para una vez, por ejemplo "
                    "por cansancio, o pedir la rutina guardada con una "
                    "diferencia, como sin un ejercicio u hoy sin él."
                ),
            },
            "day": {
                "type": "string",
                "enum": [TODAY, *WEEKDAYS],
                "description": (
                    "Día de la rutina, solo si el usuario lo dijo en la "
                    "conversación. No lo inventes."
                ),
            },
        },
        "required": ["intent"],
    },
)
# Llamada aparte y corta: con las instrucciones del chat, un modelo local
# pequeño responde o entrevista en vez de abrir el flujo.
CLASSIFY_PROMPT = (
    "Clasificas el último mensaje del usuario de una app de entrenamiento. Si "
    f"pide recomendar, crear, modificar, eliminar o adaptar una rutina, llama a "
    f"{OPEN_FLOW}. Si es una pregunta, una consulta de lo guardado, la respuesta "
    "a una pregunta del asistente o cualquier otra cosa, responde solo: no. "
    "Pedir un ejercicio o una alternativa a un ejercicio, también por dolor, "
    "es una pregunta: si el mensaje no habla de una rutina, responde solo: no"
)
# Lo anterior solo sirve para deducir el día.
CONTEXT_MESSAGES = 4


def detect_flow(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    messages: Sequence[ChatMessage],
    today: date,
) -> ChatMessage | None:
    """La respuesta que abre el flujo pedido, o None si es chat normal."""
    try:
        reply = chat_model.chat(
            [ChatMessage("system", CLASSIFY_PROMPT), *messages[-CONTEXT_MESSAGES:]],
            (OPEN_FLOW_TOOL,),
        )
    except RuntimeError:
        # Sin clasificación válida el mensaje sigue como chat normal.
        return None
    call = requested_flow(reply.tool_calls)
    return None if call is None else open_flow(training_reader, call, today)


def requested_flow(calls: Sequence[ToolCall]) -> ToolCall | None:
    """La primera llamada que abre un flujo con una intención válida."""
    return next(
        (
            call
            for call in calls
            if call.name == OPEN_FLOW and call.arguments.get("intent") in INTENTS
        ),
        None,
    )


def open_flow(
    training_reader: TrainingReader, call: ToolCall, today: date
) -> ChatMessage | None:
    intent = call.arguments["intent"]
    day = call.arguments.get("day")
    day = normalize_text(day) if isinstance(day, str) else None
    if day == TODAY:
        day = WEEKDAYS[today.weekday()]
    if day not in WEEKDAYS:
        day = None
    if intent == "recommend":
        return ChatMessage(
            "assistant", FORM_REQUEST, flow=ChatFlow(intent, "form", day)
        )
    days: tuple[str, ...] = ()
    if intent in NEEDS_ROUTINE:
        saved = {routine.weekday for routine in training_reader.get_routines()}
        if intent == "modify" and day is not None and day not in saved:
            # Añadir a un día sin rutina la crea: sigue el chat normal, que
            # propone guardarla y espera la confirmación.
            return None
        if not saved:
            return ChatMessage("assistant", NO_ROUTINES)
        if day not in saved:
            day = None
            days = tuple(weekday for weekday in WEEKDAYS if weekday in saved)
    if intent == "delete" and day is not None:
        return ask_deletion(training_reader, day)
    content = f"Quieres {LABELS[intent]}. Pulsa Continuar o sal sin cambios."
    return ChatMessage(
        "assistant", content, flow=ChatFlow(intent, "confirm", day, days)
    )


def ask_deletion(training_reader: TrainingReader, day: str) -> ChatMessage:
    """La pregunta de sí o no antes de eliminar la rutina de un día."""
    routine = training_reader.get_routine_for_weekday(day)
    if routine is None:
        return ChatMessage("assistant", NO_ROUTINE_THAT_DAY)
    # La rutina no guarda músculos: salen de los ejercicios que están en el
    # catálogo. Si no está ninguno, se la identifica por su nombre.
    groups = {
        normalize_text(exercise.name): exercise.primary_muscle_group
        for exercise in training_reader.get_catalog_exercises(
            muscle_group=None, equipment=None, level=None, excluded_joints=()
        )
    }
    found = (groups.get(normalize_text(e.name)) for e in routine.exercises)
    muscles = ", ".join(
        dict.fromkeys(MUSCLE_LABELS.get(g, g) for g in found if g is not None)
    )
    subject = (
        f"del {day_label(day)} y {muscles}"
        if muscles
        else f"«{routine.name}» del {day_label(day)}"
    )
    return ChatMessage(
        "assistant",
        f"¿Quieres eliminar la rutina {subject}?",
        flow=ChatFlow("delete", "popup", day),
    )


def flow_prompt(flow: ChatFlow) -> str:
    day = f" del {flow.day}" if flow.day else ""
    return f"El usuario quiere {LABELS[flow.intent]}{day}."
