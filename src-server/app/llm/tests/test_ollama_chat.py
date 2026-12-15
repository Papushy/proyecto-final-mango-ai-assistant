import json
import socket
import traceback

import httpx
import ollama
import pytest

from app.llm.model.ollama_chat import OllamaChatModel
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply, ToolDefinition
from app.services.model.errors import (
    ModelNotFoundError,
    ModelUnavailableError,
    ModelWithoutToolsError,
)


class FakeClient:
    def __init__(
        self, content="respuesta", thinking=None, error=None, tool_calls=None
    ):
        self.tool_calls = tool_calls
        self.prompt_tokens = None
        self.completion_tokens = None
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
                role="assistant",
                content=self.content,
                thinking=self.thinking,
                tool_calls=self.tool_calls,
            ),
            prompt_eval_count=self.prompt_tokens,
            eval_count=self.completion_tokens,
        )


MESSAGES = [ChatMessage("system", "prompt"), ChatMessage("user", "hola")]


def test_chat_sends_model_and_messages():
    client = FakeClient(content="hola a ti", thinking="razonamiento")

    reply = OllamaChatModel("un-modelo", client).chat(MESSAGES)

    assert reply == ModelReply("hola a ti")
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


def test_chat_reports_token_usage_from_ollama():
    client = FakeClient()
    client.prompt_tokens, client.completion_tokens = 42, 7

    reply = OllamaChatModel("un-modelo", client).chat(MESSAGES)

    assert (reply.usage.prompt_tokens, reply.usage.completion_tokens) == (42, 7)


def test_chat_usage_is_zero_when_ollama_reports_no_counts():
    reply = OllamaChatModel("un-modelo", FakeClient()).chat(MESSAGES)

    assert (reply.usage.prompt_tokens, reply.usage.completion_tokens) == (0, 0)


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


def test_other_errors_propagate():
    error = RuntimeError("fallo")

    with pytest.raises(RuntimeError) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert raised.value is error


def test_other_response_errors_keep_only_the_status_code():
    error = ollama.ResponseError("fallo", status_code=500)

    with pytest.raises(RuntimeError) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert str(raised.value) == "Ollama respondió 500"


def test_model_without_tools_drops_the_ollama_text():
    # Cliente real de `ollama` sin red: lee `error` del cuerpo del 400.
    def handler(request):
        return httpx.Response(
            400,
            json={"error": '"texto-de-ollama" does not support tools'},
        )

    client = ollama.Client(
        host="http://127.0.0.1:11434",
        trust_env=False,
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(ModelWithoutToolsError) as raised:
        OllamaChatModel("un-modelo", client).chat(MESSAGES, (TOOL,))

    assert raised.value.model == "un-modelo"
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__
    trace = "".join(traceback.format_exception(raised.value))
    assert "texto-de-ollama" not in trace
    assert "ResponseError" not in trace


@pytest.mark.parametrize(
    "text, status_code",
    [
        ('"un-modelo" does not support chat', 400),
        ("does not support tools", 500),
    ],
    ids=["otro_400", "otro_codigo"],
)
def test_other_capability_errors_keep_only_the_status_code(text, status_code):
    error = ollama.ResponseError(text, status_code=status_code)

    with pytest.raises(RuntimeError) as raised:
        OllamaChatModel("un-modelo", FakeClient(error=error)).chat(MESSAGES)

    assert str(raised.value) == f"Ollama respondió {status_code}"
    assert raised.value.__cause__ is None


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


TOOL = ToolDefinition(
    "una_funcion",
    "para qué sirve",
    {
        "type": "object",
        "properties": {
            "day": {"type": "string", "enum": ["hoy", "lunes"]},
            "joints": {
                "type": "array",
                "items": {"type": "string", "enum": ["rodilla"]},
            },
        },
        "required": ["day"],
    },
)
TOOL_HISTORY = [
    ChatMessage(
        "assistant", "", tool_calls=(ToolCall("una_funcion", {"day": "hoy"}),)
    ),
    ChatMessage("tool", "resultado", tool_name="una_funcion"),
]


def test_chat_sends_tools_when_given():
    client = FakeClient()

    OllamaChatModel("un-modelo", client).chat(MESSAGES, (TOOL,))

    [call] = client.calls
    assert set(call) == {
        "model",
        "messages",
        "options",
        "think",
        "keep_alive",
        "tools",
    }
    assert call["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "una_funcion",
                "description": "para qué sirve",
                "parameters": TOOL.parameters,
            },
        }
    ]


def test_chat_sends_tool_messages():
    client = FakeClient()

    OllamaChatModel("un-modelo", client).chat(TOOL_HISTORY)

    assert client.calls[0]["messages"] == [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"function": {"name": "una_funcion", "arguments": {"day": "hoy"}}}
            ],
        },
        {"role": "tool", "content": "resultado", "tool_name": "una_funcion"},
    ]
    assert "tools" not in client.calls[0]


@pytest.mark.parametrize(
    "content", [None, "", "  \n "], ids=["ausente", "vacio", "espacios"]
)
def test_tool_calls_with_empty_content_are_valid(content):
    function = ollama.Message.ToolCall.Function(
        name="una_funcion", arguments={"day": "hoy"}
    )
    client = FakeClient(
        content=content,
        tool_calls=[ollama.Message.ToolCall(function=function)],
    )

    reply = OllamaChatModel("un-modelo", client).chat(MESSAGES, (TOOL,))

    assert reply.tool_calls == (ToolCall("una_funcion", {"day": "hoy"}),)
    assert reply.content == (content or "")


def test_real_client_keeps_schema_and_tool_messages_on_the_wire():
    # Cliente real de `ollama` sin red: la librería valida y serializa.
    sent = []
    function = {"name": "una_funcion", "arguments": {"day": "lunes"}}

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "model": "un-modelo",
                "done": True,
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{"function": function}],
                },
            },
        )

    client = ollama.Client(
        host="http://127.0.0.1:11434",
        trust_env=False,
        transport=httpx.MockTransport(handler),
    )

    reply = OllamaChatModel("un-modelo", client).chat(TOOL_HISTORY, (TOOL,))

    assert reply == ModelReply("", (ToolCall("una_funcion", {"day": "lunes"}),))
    [body] = sent
    assert body["tools"][0]["function"]["parameters"] == TOOL.parameters
    assert body["messages"][0]["tool_calls"][0]["function"] == {
        "name": "una_funcion",
        "arguments": {"day": "hoy"},
    }
    assert body["messages"][1]["tool_name"] == "una_funcion"
