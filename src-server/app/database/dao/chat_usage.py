import sqlite3
from pathlib import Path

from app.services.data_model.token_usage import ChatUsage, TokenUsage, UsageSummary

_QUERY_DIR = (
    Path(__file__).resolve().parent.parent / "sqlite" / "query" / "consumo_chats"
)


def _read(file_name: str) -> str:
    return (_QUERY_DIR / file_name).read_text(encoding="utf-8").strip()


_UPSERT = _read("upsert_chat_usage.sql")
_SELECT_BY_ID = _read("select_chat_usage_by_id.sql")
_SELECT_ALL = _read("select_chat_usages.sql")
_SELECT_TOTAL = _read("select_total_usage.sql")


def _to_chat_usage(row: tuple) -> ChatUsage:
    chat_id, prompt, completion, calls, updated_at = row
    return ChatUsage(chat_id, TokenUsage(prompt, completion, calls), updated_at)


def add_chat_usage(
    connection: sqlite3.Connection,
    chat_id: str,
    usage: TokenUsage,
    updated_at: str,
) -> None:
    connection.execute(
        _UPSERT,
        (
            chat_id,
            usage.prompt_tokens,
            usage.completion_tokens,
            usage.calls,
            updated_at,
        ),
    )


def get_chat_usage_by_id(
    connection: sqlite3.Connection, chat_id: str
) -> ChatUsage | None:
    row = connection.execute(_SELECT_BY_ID, (chat_id,)).fetchone()
    return None if row is None else _to_chat_usage(row)


def get_chat_usages(connection: sqlite3.Connection) -> list[ChatUsage]:
    return [_to_chat_usage(row) for row in connection.execute(_SELECT_ALL)]


def get_usage_summary(connection: sqlite3.Connection) -> UsageSummary:
    prompt, completion, calls, chats = connection.execute(_SELECT_TOTAL).fetchone()
    return UsageSummary(TokenUsage(prompt, completion, calls), chats)
