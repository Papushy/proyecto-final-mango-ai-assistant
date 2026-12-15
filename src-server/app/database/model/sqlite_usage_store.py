import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.database.dao import chat_usage
from app.services.data_model.token_usage import ChatUsage, TokenUsage, UsageSummary
from app.services.model.usage_store import UsageStore


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class SqliteUsageStore(UsageStore):
    def __init__(
        self, database_path: Path, now: Callable[[], str] = _utc_now
    ) -> None:
        self._database_path = database_path
        self._now = now

    def record(self, chat_id: str, usage: TokenUsage) -> None:
        with self._connection(write=True) as connection:
            chat_usage.add_chat_usage(connection, chat_id, usage, self._now())

    def get_chat_usage(self, chat_id: str) -> ChatUsage | None:
        with self._connection() as connection:
            return chat_usage.get_chat_usage_by_id(connection, chat_id)

    def get_chat_usages(self) -> list[ChatUsage]:
        with self._connection() as connection:
            return chat_usage.get_chat_usages(connection)

    def get_summary(self) -> UsageSummary:
        with self._connection() as connection:
            return chat_usage.get_usage_summary(connection)

    @contextmanager
    def _connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        # Sin crear la base: si no existe, falla. as_uri() solo admite rutas
        # absolutas.
        mode = "rw" if write else "ro"
        uri = f"{self._database_path.resolve().as_uri()}?mode={mode}"
        connection = sqlite3.connect(uri, uri=True)
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
