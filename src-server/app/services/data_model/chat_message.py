from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from app.services.data_model.chat_flow import ChatFlow


Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str
    tool_calls: tuple[ToolCall, ...] = ()
    tool_name: str | None = None
    flow: ChatFlow | None = None
