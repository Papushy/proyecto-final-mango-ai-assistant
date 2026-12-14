import socket

import httpx
import ollama
import pytest

from app.llm.model.ollama_chat import OllamaChatModel
from app.services.data_model.chat_message import ChatMessage
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError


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
            "options": {"num_ctx": 16384},
            "think": False,
            "keep_alive": "30m",
        }
    ]


@pytest.mark.parametrize("model", ["qwen3.5:9b", "llama3.2"])
def test_chat_disables_thinking_for_any_model(model):
    client = FakeClient()

    OllamaChatModel(model, client).chat(MESSAGES)

    assert client.calls[0]["model"] == model
    assert client.calls[0]["think"] is False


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


@pytest.mark.parametrize(
    "error",
    [httpx.ReadError("corte"), httpx.RemoteProtocolError("corte")],
    ids=["red", "protocolo_remoto"],
)
def test_network_errors_become_model_unavailable(error):
    with pytest.raises(ModelUnavailableError) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert raised.value.__cause__ is error


def test_other_transport_errors_propagate():
    error = httpx.ReadTimeout("tarda demasiado")

    with pytest.raises(httpx.ReadTimeout) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert raised.value is error


@pytest.mark.parametrize(
    "content", [None, "", "  \n\t "], ids=["ausente", "vacio", "espacios"]
)
def test_empty_reply_raises(content):
    client = FakeClient(content=content, thinking="razonamiento")

    with pytest.raises(RuntimeError):
        OllamaChatModel("un-modelo", client).chat(MESSAGES)
