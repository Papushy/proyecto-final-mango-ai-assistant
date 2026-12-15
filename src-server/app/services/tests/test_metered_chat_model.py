import pytest

from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ModelReply
from app.services.data_model.token_usage import TokenUsage
from app.services.model.metered_chat_model import MeteredChatModel

MESSAGES = [ChatMessage("user", "hola")]


class Scripted:
    def __init__(self, *steps):
        self.steps = list(steps)

    def chat(self, messages, tools=()):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def test_sums_tokens_and_counts_calls():
    model = MeteredChatModel(
        Scripted(
            ModelReply("a", usage=TokenUsage(10, 3)),
            ModelReply("b", usage=TokenUsage(20, 5)),
        )
    )

    model.chat(MESSAGES)
    reply = model.chat(MESSAGES)

    assert reply.content == "b"
    assert model.usage == TokenUsage(30, 8, 2)
    assert model.usage.total_tokens == 38


def test_keeps_usage_of_calls_before_a_failure():
    model = MeteredChatModel(
        Scripted(ModelReply("a", usage=TokenUsage(7, 2)), RuntimeError("fallo"))
    )
    model.chat(MESSAGES)

    with pytest.raises(RuntimeError):
        model.chat(MESSAGES)

    assert model.usage == TokenUsage(7, 2, 1)
