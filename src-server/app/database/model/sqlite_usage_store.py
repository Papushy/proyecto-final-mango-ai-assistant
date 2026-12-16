import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.database.dao import chat_usage
from app.database.data_model.chat_usage import ChatUsageRow
from app.services.data_model.token_usage import ChatUsage, TokenUsage, UsageSummary
from app.services.model.errors import UsageStoreError
from app.services.model.usage_store import UsageStore


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _to_usage(row: ChatUsageRow) -> ChatUsage:
    return ChatUsage(
        row.chat_id,
        TokenUsage(row.prompt_tokens, row.completion_tokens, row.calls),
        row.updated_at,
    )


class SqliteUsageStore(UsageStore):
    def __init__(
        self, database_path: Path, now: Callable[[], str] = _utc_now
    ) -> None:
        self._database_path = database_path
        self._now = now

    def record(self, chat_id: str, usage: TokenUsage) -> None:
        try:
            with self._connection(write=True) as connection:
                chat_usage.add_chat_usage(
                    connection,
                    chat_id,
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    calls=usage.calls,
                    updated_at=self._now(),
                )
        except (sqlite3.Error, OSError) as error:
            raise UsageStoreError() from error

    def get_chat_usage(self, chat_id: str) -> ChatUsage | None:
        with self._connection() as connection:
            row = chat_usage.get_chat_usage_by_id(connection, chat_id)
        return None if row is None else _to_usage(row)

    def get_chat_usages(self) -> list[ChatUsage]:
        with self._connection() as connection:
            rows = chat_usage.get_chat_usages(connection)
        return [_to_usage(row) for row in rows]

    def get_summary(self) -> UsageSummary:
        with self._connection() as connection:
            total = chat_usage.get_usage_summary(connection)
        return UsageSummary(
            TokenUsage(total.prompt_tokens, total.completion_tokens, total.calls),
            total.chat_count,
        )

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
