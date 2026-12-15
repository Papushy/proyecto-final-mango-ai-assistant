from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.services.data_model.chat_message import ToolCall
from app.services.data_model.token_usage import TokenUsage


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters: Mapping[str, Any]  # JSON Schema


@dataclass(frozen=True)
class ModelReply:
    content: str
    tool_calls: tuple[ToolCall, ...] = ()
    usage: TokenUsage = TokenUsage()


@dataclass(frozen=True)
class ToolResult:
    content: str
    avoids_joints: bool = False
    proposed_change: str | None = None
    applied_change: str | None = None
