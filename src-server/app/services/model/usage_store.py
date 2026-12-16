from typing import Protocol

from app.services.data_model.token_usage import (
    ChatUsage,
    TokenUsage,
    UsageSummary,
)


class UsageStore(Protocol):
    """Consumo de tokens por chat. Solo guarda números y el identificador del
    chat, nunca texto de la conversación."""

    def record(self, chat_id: str, usage: TokenUsage) -> None:
        """Suma `usage` al consumo del chat; lo crea si no existe."""
        ...

    def get_chat_usage(self, chat_id: str) -> ChatUsage | None: ...

    def get_chat_usages(self) -> list[ChatUsage]: ...

    def get_summary(self) -> UsageSummary: ...
