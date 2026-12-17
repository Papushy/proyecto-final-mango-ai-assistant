"""Control de que la respuesta no proponga lo que carga lo que se quiere evitar."""

from collections.abc import Sequence

from app.domain.joint_safety import allowed_list, unsafe_proposal
from app.services.chat.prompts import CORRECTION, FALLBACK, SWAP_FALLBACK
from app.services.chat_tools.definitions import GET_ROUTINE_FOR_DAY
from app.services.data_model.chat_instructions import ChatInstructions
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.model.chat_model import ChatModel
from app.services.routine_changes.tool_names import DELETE_EXERCISE, DELETE_ROUTINE

# Con solo estas llamadas la respuesta habla de lo guardado, no propone.
READ_OR_DELETE = (GET_ROUTINE_FOR_DAY, DELETE_ROUTINE, DELETE_EXERCISE)


def replace_unsafe_content(
    chat_model: ChatModel,
    conversation: Sequence[ChatMessage],
    content: str,
    calls: Sequence[ToolCall],
    instructions: ChatInstructions,
) -> str:
    """Pide al modelo que corrija una propuesta que no puede hacer.

    Si insiste, responde el servidor con los ejercicios admitidos.
    """
    allowed = instructions.allowed
    checked = [e for e in instructions.catalog if e not in instructions.mentioned]
    only_saved = bool(calls) and all(c.name in READ_OR_DELETE for c in calls)
    if only_saved or not unsafe_proposal(content, allowed, checked):
        return content
    content = chat_model.chat(
        [
            *conversation,
            ChatMessage("assistant", content),
            ChatMessage("user", CORRECTION),
        ]
    ).content
    # Último recurso si el modelo insiste en proponer lo que no puede.
    if not content.strip() or unsafe_proposal(content, allowed, checked):
        fallback = SWAP_FALLBACK if instructions.swapping else FALLBACK
        content = f"{fallback}\n{allowed_list(allowed)}"
    return content
