import sqlite3
from pathlib import Path

from app.database.data_model.chat_usage import (
    ChatUsageRow,
    TotalUsageRow,
    _to_chat_usage_row,
    _to_total_usage_row,
)

_QUERY_DIR = (
    Path(__file__).resolve().parent.parent / "sqlite" / "query" / "consumo_chats"
)


def _read(file_name: str) -> str:
    return (_QUERY_DIR / file_name).read_text(encoding="utf-8").strip()


_UPSERT = _read("upsert_chat_usage.sql")
_SELECT_BY_ID = _read("select_chat_usage_by_id.sql")
_SELECT_ALL = _read("select_chat_usages.sql")
_SELECT_TOTAL = _read("select_total_usage.sql")


def add_chat_usage(
    connection: sqlite3.Connection,
    chat_id: str,
    *,
    prompt_tokens: int,
    completion_tokens: int,
    calls: int,
    updated_at: str,
) -> None:
    connection.execute(
        _UPSERT,
        (chat_id, prompt_tokens, completion_tokens, calls, updated_at),
    )


def get_chat_usage_by_id(
    connection: sqlite3.Connection, chat_id: str
) -> ChatUsageRow | None:
    row = connection.execute(_SELECT_BY_ID, (chat_id,)).fetchone()
    return None if row is None else _to_chat_usage_row(row)


def get_chat_usages(connection: sqlite3.Connection) -> list[ChatUsageRow]:
    return [_to_chat_usage_row(row) for row in connection.execute(_SELECT_ALL)]


def get_usage_summary(connection: sqlite3.Connection) -> TotalUsageRow:
    return _to_total_usage_row(connection.execute(_SELECT_TOTAL).fetchone())
