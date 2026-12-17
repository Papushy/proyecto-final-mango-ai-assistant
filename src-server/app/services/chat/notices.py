"""Avisos que el servidor añade a la respuesta."""

import re
from collections.abc import Sequence

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.joint_safety import (
    PROFESSIONAL_NOTICE,
    joints_in_message,
    proposes_exercises,
)
from app.domain.load_policy import GUIDANCE_NOTE, dictated_weight
from app.domain.wording import collapse_spaces
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ToolResult
from app.services.routine_changes.confirmation import APPLIED_PREFIX, proposal_text
from app.services.routine_changes.corrections import recent_requests

_KILOS = re.compile(r"\d\s*(kg|kilo)", re.IGNORECASE)
NOTHING_SAVED = "No se ha guardado nada."
ASK_AGAIN = f"{NOTHING_SAVED} Vuelve a pedirme el cambio y te lo propondré."


def with_guidance(
    content: str, messages: Sequence[ChatMessage], reads_saved: bool
) -> str:
    if (
        reads_saved
        or not _KILOS.search(content)
        or "orientativ" in content.lower()
        or dictated_weight(recent_requests(messages))
    ):
        return content
    return f"{content}\n\n{GUIDANCE_NOTE}"


def with_notice(
    reply: ChatMessage,
    joints: Sequence[str],
    messages: Sequence[ChatMessage],
) -> ChatMessage:
    """Antepone el aviso si el último mensaje menciona una molestia."""
    if not (joints and just_declared(messages)):
        return reply
    return ChatMessage(
        "assistant",
        f"{PROFESSIONAL_NOTICE}\n\n{reply.content}",
        flow=reply.flow,
    )


def with_medical_notice(
    content: str,
    results: Sequence[ToolResult],
    messages: Sequence[ChatMessage],
    joints: Sequence[str],
    catalog: Sequence[CatalogExerciseSummary],
) -> str:
    """Pone el aviso de consultar a un profesional donde corresponde."""
    # El modelo puede copiar el aviso de una respuesta anterior del historial.
    avoided = any(result.avoids_joints for result in results)
    if joints and (
        avoided
        or just_declared(messages)
        or proposes_exercises(content, catalog)
    ):
        content = content.replace(PROFESSIONAL_NOTICE, "").strip()
        return f"{PROFESSIONAL_NOTICE}\n\n{content}"
    if avoided and PROFESSIONAL_NOTICE not in content:
        return f"{content}\n\n{PROFESSIONAL_NOTICE}"
    return content


def just_declared(messages: Sequence[ChatMessage]) -> bool:
    if not messages or messages[-1].role != "user":
        return False
    previous = messages[-2].content if len(messages) > 1 else ""
    return bool(joints_in_message(messages[-1].content, previous))


def add_notices(
    content: str, results: Sequence[ToolResult], confirmation: str | None
) -> str:
    # El servidor añade la descripción del cambio; si el modelo ya la copió, no
    # se repite.
    proposed = next((r.proposed_change for r in results if r.proposed_change), None)
    applied = next((r.applied_change for r in results if r.applied_change), None)
    notices = []
    if proposed:
        notices.append(proposal_text(proposed))
    if applied:
        notices.append(f"{APPLIED_PREFIX}\n{applied}")
    elif confirmation is not None:
        notices.append(NOTHING_SAVED)
    for notice in notices:
        if collapse_spaces(notice) not in collapse_spaces(content):
            content = f"{content}\n\n{notice}"
    return content
