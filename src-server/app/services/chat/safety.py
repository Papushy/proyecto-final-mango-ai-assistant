"""Control de que la respuesta no proponga lo que carga lo que se quiere evitar."""

from collections.abc import Sequence

from app.domain.joint_safety import allowed_list, unsafe_proposal
from app.domain.wording import normalize_text
from app.domain.data_model.training import CatalogExerciseSummary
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
    # Al cambiar un ejercicio hay una opción válida: si el modelo no la ofrece
    # (a veces dice que no puede recomendar nada), responde el servidor.
    # Si la opción carga la articulación lesionada, el modelo la describía a
    # veces como segura: responde siempre el servidor.
    if instructions.swapping and not only_saved and allowed:
        loads_joint = any(
            set(instructions.joints) & set(option.joints) for option in allowed
        )
        if loads_joint or not _names_an_option(content, allowed):
            return f"{SWAP_FALLBACK}\n{allowed_list(allowed)}"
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


def _names_an_option(content: str, options: Sequence[CatalogExerciseSummary]) -> bool:
    said = normalize_text(content)
    return any(normalize_text(option.name) in said for option in options)
