import pytest

from app.services.chat import SYSTEM_PROMPT, reply_to_chat
from app.services.data_model.chat_message import ChatMessage
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError


class FakeChatModel:
    def __init__(self, reply="respuesta", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def chat(self, messages):
        self.calls.append(list(messages))
        if self.error:
            raise self.error
        return self.reply


def test_reply_puts_system_prompt_before_history():
    history = [
        ChatMessage("user", "uno"),
        ChatMessage("assistant", "dos"),
        ChatMessage("user", "tres"),
    ]
    model = FakeChatModel()

    reply = reply_to_chat(model, history)

    assert SYSTEM_PROMPT.strip()
    assert model.calls == [[ChatMessage("system", SYSTEM_PROMPT), *history]]
    assert reply == ChatMessage("assistant", "respuesta")


@pytest.mark.parametrize(
    "error", [ModelUnavailableError(), ModelNotFoundError("modelo")]
)
def test_reply_lets_model_errors_through(error):
    with pytest.raises(type(error)):
        reply_to_chat(FakeChatModel(error=error), [ChatMessage("user", "hola")])
