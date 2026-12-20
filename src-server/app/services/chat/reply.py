"""Respuesta a un mensaje del chat."""

from collections.abc import Sequence
from datetime import date

from app.domain.joint_safety import STOP_TRAINING_NOTICE, joints_to_avoid, pain_again
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.services.chat.instructions import asks_for_swap, build_instructions
from app.services.chat.notices import (
    ASK_AGAIN,
    add_notices,
    with_guidance,
    with_medical_notice,
    with_notice,
)
from app.services.chat.safety import replace_unsafe_content
from app.services.chat.tool_round import correct_calls, open_requested_review, run_calls
from app.services.chat_flows import ask_deletion, detect_flow
from app.services.chat_tools.definitions import GET_ROUTINE_FOR_DAY, build_tools
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ToolResult
from app.services.exercise_alternatives import (
    alternatives_context,
    follow_up_context,
    safe_suggestions,
)
from app.services.model.chat_model import ChatModel
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes.apply import handle_change
from app.services.routine_changes.confirmation import (
    APPLIED_PREFIX,
    confirmation_for,
    is_plain_confirmation,
    proposal_text,
)
from app.services.routine_changes.corrections import allowed_fields
from app.services.routine_changes.tool_names import WRITE_TOOLS
from app.services.routine_review.extraction import request_changes
from app.services.routine_review.scope import REVIEW_INTENTS

MAX_TOOL_CALLS = 4


def reply_to_chat(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    training_writer: TrainingWriter,
    messages: Sequence[ChatMessage],
    today: date,
    pending_changes: PendingChanges,
    detect_intent: bool = False,
    flow: ChatFlow | None = None,
    beginner: bool = False,
) -> ChatMessage:
    loads = allowed_fields(messages, beginner)
    confirmation = confirmation_for(messages)
    plain = confirmation is not None and is_plain_confirmation(
        messages[-1].content
    )
    joints = joints_to_avoid(messages)
    # Con el dolor repetido la respuesta es fija: el modelo seguía proponiendo
    # ejercicios, a veces con nombres que el control no reconoce.
    if pain_again(messages):
        return ChatMessage("assistant", STOP_TRAINING_NOTICE)
    # Eliminar una rutina se decide con botones: el modelo no interviene.
    if flow is not None and flow.intent == "delete" and flow.day:
        return with_notice(
            ask_deletion(training_reader, flow.day), joints, messages
        )
    # Un «sí» sin más aplica el cambio recordado sin depender del modelo. Si
    # no se puede aplicar tal como se propuso, la conversación sigue con él.
    if plain:
        call = pending_changes.take(confirmation)
        if call is not None:
            result = handle_change(
                training_reader,
                training_writer,
                call,
                today,
                confirmation,
                joints,
            )
            if result.applied_change:
                return ChatMessage(
                    "assistant",
                    f"{APPLIED_PREFIX}\n{result.applied_change}",
                )
    context = None
    if confirmation is None:
        context = alternatives_context(
            training_reader, messages[-1].content, joints
        ) or follow_up_context(training_reader, messages, joints)
    # Un ejercicio suelto con articulaciones a evitar lo decide el servidor: el
    # modelo entrevistaba, abría un formulario o solo decía que parase.
    if context is None and confirmation is None and flow is None and joints:
        suggestions = safe_suggestions(training_reader, messages, joints)
        if suggestions is not None:
            return with_notice(
                ChatMessage("assistant", suggestions), joints, messages
            )
    asks_swap = asks_for_swap(context, messages[-1].content)
    # Una respuesta a una propuesta sigue con ella, no abre un flujo.
    if detect_intent and confirmation is None and not asks_swap:
        opened = detect_flow(chat_model, training_reader, messages, today)
        if opened is not None:
            return with_notice(opened, joints, messages)
    tools = build_tools(training_reader.get_catalog_filters())
    reviewing = (
        flow is not None
        and flow.intent in REVIEW_INTENTS
        and confirmation is None
    )
    instructions = build_instructions(
        training_reader,
        today,
        messages[-1].content,
        context,
        joints,
        flow,
        beginner,
        reviewing,
    )
    if reviewing:
        opened = open_requested_review(
            training_reader,
            request_changes(chat_model, training_reader, messages, flow, tools),
            today,
            flow,
            messages,
            joints,
            loads,
        )
        if opened is not None:
            return opened
    conversation = [ChatMessage("system", instructions.system_prompt), *messages]
    first = chat_model.chat(conversation, tools)
    calls = correct_calls(
        training_reader,
        first.tool_calls[:MAX_TOOL_CALLS],
        messages[-1].content,
        today,
        loads,
    )
    results: list[ToolResult] = []
    content = first.content
    if reviewing:
        opened = open_requested_review(
            training_reader, calls, today, flow, messages, joints, loads
        )
        if opened is not None:
            return opened
    if calls:
        results = run_calls(
            training_reader,
            training_writer,
            calls,
            today,
            confirmation,
            joints,
            "weight_kg" in loads,
        )
        conversation += [
            ChatMessage("assistant", first.content, tool_calls=calls),
            *(
                ChatMessage("tool", result.content, tool_name=call.name)
                for call, result in zip(calls, results)
            ),
        ]
        content = chat_model.chat(conversation).content
        # El adaptador admite texto vacío si la respuesta trae llamadas; aquí
        # ya no se ejecutan, así que no queda respuesta.
        if not content.strip():
            raise RuntimeError("El modelo devolvió una respuesta sin contenido")
        for call, result in zip(calls, results):
            if result.proposed_change:
                pending_changes.remember(
                    proposal_text(result.proposed_change), call
                )
    # Sin llamada de escritura no hay nada guardado: el texto del modelo podría
    # afirmar lo contrario.
    if plain and not any(call.name in WRITE_TOOLS for call in calls):
        content = ASK_AGAIN

    if joints:
        content = replace_unsafe_content(
            chat_model, conversation, content, calls, instructions
        )
    content = with_medical_notice(
        content, results, messages, joints, instructions.catalog
    )
    # Un peso que no dictó el usuario ni está guardado es una propuesta.
    reads = any(call.name == GET_ROUTINE_FOR_DAY for call in calls)
    content = with_guidance(content, messages, reads)
    # El flujo sigue por escrito hasta que se guarda un cambio.
    applied = any(result.applied_change for result in results)
    return ChatMessage(
        "assistant",
        add_notices(content, results, confirmation),
        flow=None if flow is None or applied else ChatFlow(flow.intent, "text", flow.day),
    )
