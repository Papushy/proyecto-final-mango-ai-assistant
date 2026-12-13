from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol


Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str


class ChatModel(Protocol):
    def chat(self, messages: Sequence[ChatMessage]) -> str: ...


class ModelUnavailableError(Exception):
    """El modelo no responde."""


class ModelNotFoundError(Exception):
    """El modelo no está descargado."""

    def __init__(self, model: str) -> None:
        super().__init__(model)
        self.model = model


SYSTEM_PROMPT = (
    "Eres Mango AI Assistant, un asistente de entrenamiento. "
    "Responde siempre en español y solo sobre entrenamiento; si te preguntan "
    "por otra cosa, di que solo puedes ayudar con el entrenamiento. "
    "Tus consejos son orientativos: no son consejos médicos ni sustituyen a "
    "un profesional. "
    "Todavía no puedes consultar, crear, editar ni eliminar rutinas; si te "
    "lo piden, avisa de ello. No inventes ninguna rutina guardada."
)


def reply_to_chat(
    chat_model: ChatModel, messages: Sequence[ChatMessage]
) -> ChatMessage:
    content = chat_model.chat(
        [ChatMessage("system", SYSTEM_PROMPT), *messages]
    )
    return ChatMessage("assistant", content)
