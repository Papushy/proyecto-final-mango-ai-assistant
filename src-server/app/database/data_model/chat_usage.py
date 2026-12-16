from dataclasses import dataclass


@dataclass(frozen=True)
class ChatUsageRow:
    chat_id: str
    prompt_tokens: int
    completion_tokens: int
    calls: int
    updated_at: str


@dataclass(frozen=True)
class TotalUsageRow:
    prompt_tokens: int
    completion_tokens: int
    calls: int
    chat_count: int


def _to_chat_usage_row(row: tuple) -> ChatUsageRow:
    return ChatUsageRow(*row)


def _to_total_usage_row(row: tuple) -> TotalUsageRow:
    return TotalUsageRow(*row)
