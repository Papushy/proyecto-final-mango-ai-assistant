import socket

import ollama
import pytest

from app.llm.ollama_chat import OllamaChatModel
from app.services.chat import (
    ChatMessage,
    ModelNotFoundError,
    ModelUnavailableError,
)


class FakeClient:
    def __init__(self, content="respuesta", thinking=None, error=None):
        self.content = content
        self.thinking = thinking
        self.error = error
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return ollama.ChatResponse(
            message=ollama.Message(
                role="assistant", content=self.content, thinking=self.thinking
            )
        )


MESSAGES = [ChatMessage("system", "prompt"), ChatMessage("user", "hola")]


def test_chat_sends_model_and_messages():
    client = FakeClient(content="hola a ti", thinking="razonamiento")

    reply = OllamaChatModel("un-modelo", client).chat(MESSAGES)

    assert reply == "hola a ti"
    # Exactamente estos argumentos: ni `stream` ni `tools`.
    assert client.calls == [
        {
            "model": "un-modelo",
            "messages": [
                {"role": "system", "content": "prompt"},
                {"role": "user", "content": "hola"},
            ],
        }
    ]


def test_connection_error_becomes_model_unavailable():
    error = ConnectionError("sin conexión")

    with pytest.raises(ModelUnavailableError) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert raised.value.__cause__ is error


def test_real_client_without_server_becomes_model_unavailable():
    # Cliente real de `ollama` contra un puerto local que nadie escucha.
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
        client = ollama.Client(
            host=f"http://127.0.0.1:{port}", trust_env=False, timeout=10
        )

        with pytest.raises(ModelUnavailableError):
            OllamaChatModel("un-modelo", client).chat(MESSAGES)


def test_404_becomes_model_not_found():
    error = ollama.ResponseError("not found", status_code=404)

    with pytest.raises(ModelNotFoundError) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert raised.value.model == "un-modelo"
    assert raised.value.__cause__ is error


@pytest.mark.parametrize(
    "error",
    [ollama.ResponseError("fallo", status_code=500), RuntimeError("fallo")],
)
def test_other_response_errors_propagate(error):
    with pytest.raises(type(error)) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert raised.value is error
