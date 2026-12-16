"""Flujos del chat: la acción que pide el usuario y lo que necesita para seguir."""

from collections.abc import Sequence
from datetime import date
from typing import get_args

from app.services.data_model.chat_flow import ChatFlow, FlowIntent
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolDefinition
from app.services.data_model.training import WEEKDAYS
from app.services.model.chat_model import ChatModel
from app.services.model.training_reader import TrainingReader
from app.services.routine_changes import TODAY, normalize_text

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
                    "cambiar una rutina guardada de forma permanente. delete: "
                    "eliminarla. adapt: ajustarla solo para una vez, por "
                    "ejemplo por cansancio."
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
    "a una pregunta del asistente o cualquier otra cosa, responde solo: no"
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
) -> ChatMessage:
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
        if not saved:
            return ChatMessage("assistant", NO_ROUTINES)
        if day not in saved:
            day = None
            days = tuple(weekday for weekday in WEEKDAYS if weekday in saved)
    content = f"Quieres {LABELS[intent]}. Pulsa Continuar o sal sin cambios."
    return ChatMessage(
        "assistant", content, flow=ChatFlow(intent, "confirm", day, days)
    )


def flow_prompt(flow: ChatFlow) -> str:
    day = f" del {flow.day}" if flow.day else ""
    return f"El usuario quiere {LABELS[flow.intent]}{day}."
