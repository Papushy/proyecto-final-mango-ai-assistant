from collections.abc import Sequence
from typing import Protocol

from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ModelReply, ToolDefinition


class ChatModel(Protocol):
    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] = (),
    ) -> ModelReply: ...
