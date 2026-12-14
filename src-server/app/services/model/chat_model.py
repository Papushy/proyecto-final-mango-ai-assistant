from collections.abc import Sequence
from typing import Protocol

from app.services.data_model.chat_message import ChatMessage


class ChatModel(Protocol):
    def chat(self, messages: Sequence[ChatMessage]) -> str: ...
