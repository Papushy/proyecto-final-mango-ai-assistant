"""Llamada al modelo que convierte lo pedido en cambios de la rutina."""

import json
import re
from collections.abc import Sequence
from dataclasses import replace

from app.domain.model.training_reader import TrainingReader
from app.domain.wording import day_label, describe_exercise
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolDefinition
from app.services.model.chat_model import ChatModel
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
)
from app.services.routine_review.scope import tools_for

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
# Algunos modelos devuelven una sola llamada por respuesta aunque se pidan
# varios cambios. Si el mensaje enumera cambios y la respuesta trae una sola
# llamada, se les pregunta por los que faltan, como mucho esta cantidad de veces.
MAX_EXTRA_ROUNDS = 3
LISTS_CHANGES = re.compile(r",|\b(y|e|ni|además|también)\b", re.IGNORECASE)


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
    available = tuple(
        replace(tool, description=TOOL_DESCRIPTIONS[tool.name])
        for tool in tools
        if tool.name in tools_for(flow)
    )
    conversation = [ChatMessage("system", prompt), *messages[-CONTEXT_MESSAGES:]]
    several = LISTS_CHANGES.search(messages[-1].content) is not None
    calls: list[ToolCall] = []
    for _ in range(1 + (MAX_EXTRA_ROUNDS if several else 0)):
        try:
            reply = chat_model.chat(conversation, available)
        except RuntimeError:
            # Sin respuesta válida el mensaje sigue por el chat normal.
            break
        new = [
            call
            for call in reply.tool_calls
            if call.name in tools_for(flow) and _key(call) not in map(_key, calls)
        ]
        if not new:
            break
        calls.extend(new)
        # Con varias llamadas juntas el modelo ya agrupa los cambios.
        if len(reply.tool_calls) != 1:
            break
        conversation += [
            ChatMessage("assistant", reply.content, tool_calls=reply.tool_calls),
            *(
                ChatMessage("tool", "hecho", tool_name=call.name)
                for call in reply.tool_calls
            ),
        ]
    return tuple(calls)


def _key(call: ToolCall) -> tuple[str, str]:
    return call.name, json.dumps(call.arguments, sort_keys=True).lower()
