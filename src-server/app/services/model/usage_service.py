from app.services.data_model.token_usage import ChatUsage, UsageSummary
from app.services.model.usage_store import UsageStore


class UsageService:
    """Casos de uso de consulta del consumo de tokens."""

    def __init__(self, store: UsageStore) -> None:
        self._store = store

    def get_overview(self) -> tuple[UsageSummary, list[ChatUsage]]:
        return self._store.get_summary(), self._store.get_chat_usages()

    def get_chat_usage(self, chat_id: str) -> ChatUsage | None:
        return self._store.get_chat_usage(chat_id)
