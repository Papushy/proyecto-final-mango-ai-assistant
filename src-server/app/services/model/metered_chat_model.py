from collections.abc import Sequence

from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ModelReply, ToolDefinition
from app.services.data_model.token_usage import TokenUsage
from app.services.model.chat_model import ChatModel


class MeteredChatModel(ChatModel):
    """Envuelve un modelo y suma los tokens de cada llamada.

    Una instancia por petición: una respuesta del chat puede hacer varias
    llamadas al modelo y `usage` las acumula todas, también si una falla.
    """

    def __init__(self, inner: ChatModel) -> None:
        self._inner = inner
        self.usage = TokenUsage()

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] = (),
    ) -> ModelReply:
        reply = self._inner.chat(messages, tools)
        self.usage += TokenUsage(
            reply.usage.prompt_tokens, reply.usage.completion_tokens, 1
        )
        return reply
