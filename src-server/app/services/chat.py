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
    "Responde de forma breve y directa: solo lo esencial de lo que se te "
    "pregunta, sin introducciones, repeticiones ni resúmenes finales. "
    "Da más detalle solo cuando el usuario lo pida. La brevedad no quita "
    "datos: si pide un plan concreto, incluye todo lo que pide, como las "
    "series y repeticiones de cada ejercicio. "
    "Siempre que el usuario mencione dolor o una lesión, aunque pida otra "
    "cosa, como una rutina, empieza la respuesta diciendo que pare el "
    "ejercicio que duele y que consulte a un profesional, sin esperar a ver si "
    "el dolor sigue o empeora. No propongas seguir haciendo ese ejercicio ni "
    "lo incluyas en la rutina o el plan que pida, tampoco con menos carga, sin "
    "peso o con la barra vacía. "
    "Responde siempre en español y solo sobre entrenamiento; si te preguntan "
    "por otra cosa, di que solo puedes ayudar con el entrenamiento. "
    "No des consejos médicos ni diagnósticos. "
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
