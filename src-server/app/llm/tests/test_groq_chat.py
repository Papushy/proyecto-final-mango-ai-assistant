import json
import traceback

import httpx
import pytest

from app.llm.model.groq_chat import CHAT_URL, GroqChatModel
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply, ToolDefinition
from app.services.model.errors import (
    ModelNotFoundError,
    ModelTimeoutError,
    ModelUnauthorizedError,
    ModelUnavailableError,
    RateLimitedError,
)

MESSAGES = [ChatMessage("system", "prompt"), ChatMessage("user", "hola")]
TOOL = ToolDefinition(
    "una_funcion",
    "para qué sirve",
    {"type": "object", "properties": {"day": {"type": "string"}}},
)


def model_with(handler, model="openai/gpt-oss-20b", api_key="clave"):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GroqChatModel(model, api_key, client)


def replying(message, sent=None, status=200):
    def handler(request):
        if sent is not None:
            sent.append(request)
        return httpx.Response(status, json={"choices": [{"message": message}]})

    return handler


def test_chat_sends_model_messages_and_key():
    sent = []

    reply = model_with(replying({"content": "hola a ti"}, sent)).chat(MESSAGES)

    assert reply == ModelReply("hola a ti")
    [request] = sent
    assert str(request.url) == CHAT_URL
    assert request.headers["authorization"] == "Bearer clave"
    assert json.loads(request.content) == {
        "model": "openai/gpt-oss-20b",
        "messages": [
            {"role": "system", "content": "prompt"},
            {"role": "user", "content": "hola"},
        ],
        "max_completion_tokens": 2048,
        "reasoning_effort": "low",
        "include_reasoning": False,
    }


def test_other_models_get_no_reasoning_arguments():
    sent = []

    model_with(replying({"content": "x"}, sent), model="otro").chat(MESSAGES)

    body = json.loads(sent[0].content)
    assert "reasoning_effort" not in body
    assert "include_reasoning" not in body


def test_chat_sends_tools_and_links_results_to_calls():
    sent = []
    history = [
        ChatMessage(
            "assistant",
            "",
            tool_calls=(
                ToolCall("una_funcion", {"day": "hoy"}),
                ToolCall("una_funcion", {"day": "lunes"}),
            ),
        ),
        ChatMessage("tool", "uno", tool_name="una_funcion"),
        ChatMessage("tool", "dos", tool_name="una_funcion"),
    ]

    model_with(replying({"content": "x"}, sent)).chat(history, (TOOL,))

    body = json.loads(sent[0].content)
    assert body["tools"][0]["function"]["parameters"] == TOOL.parameters
    calls = body["messages"][0]["tool_calls"]
    assert [json.loads(c["function"]["arguments"]) for c in calls] == [
        {"day": "hoy"},
        {"day": "lunes"},
    ]
    assert [m["tool_call_id"] for m in body["messages"][1:]] == [
        calls[0]["id"],
        calls[1]["id"],
    ]


@pytest.mark.parametrize("content", [None, "", "  \n "])
def test_tool_calls_with_empty_content_are_valid(content):
    message = {
        "content": content,
        "tool_calls": [
            {"function": {"name": "una_funcion", "arguments": '{"day": "hoy"}'}}
        ],
    }

    reply = model_with(replying(message)).chat(MESSAGES, (TOOL,))

    assert reply.tool_calls == (ToolCall("una_funcion", {"day": "hoy"}),)


@pytest.mark.parametrize("arguments", ["no es json", "[1]"])
def test_invalid_tool_arguments_raise_without_model_text(arguments):
    message = {
        "tool_calls": [{"function": {"name": "f", "arguments": arguments}}]
    }

    with pytest.raises(RuntimeError) as raised:
        model_with(replying(message)).chat(MESSAGES, (TOOL,))

    assert arguments not in "".join(traceback.format_exception(raised.value))


@pytest.mark.parametrize("content", [None, "", "  \n\t "])
def test_empty_reply_raises(content):
    with pytest.raises(RuntimeError):
        model_with(replying({"content": content})).chat(MESSAGES)


def test_missing_key_does_not_call_groq():
    def handler(request):
        raise AssertionError("no debe llamar")

    with pytest.raises(ModelUnauthorizedError):
        model_with(handler, api_key="").chat(MESSAGES)


@pytest.mark.parametrize(
    "status, error",
    [
        (401, ModelUnauthorizedError),
        (403, ModelUnauthorizedError),
        (404, ModelNotFoundError),
        (413, RateLimitedError),
        (429, RateLimitedError),
        (500, ModelUnavailableError),
        (503, ModelUnavailableError),
        (400, RuntimeError),
    ],
)
def test_http_errors_drop_the_body(status, error):
    def handler(request):
        return httpx.Response(status, json={"error": "texto-de-groq"})

    with pytest.raises(error) as raised:
        model_with(handler).chat(MESSAGES)

    assert "texto-de-groq" not in "".join(
        traceback.format_exception(raised.value)
    )


@pytest.mark.parametrize(
    "error, expected",
    [
        (httpx.ReadTimeout("tarde"), ModelTimeoutError),
        (httpx.ConnectError("sin red"), ModelUnavailableError),
        (httpx.RemoteProtocolError("corte"), ModelUnavailableError),
        (httpx.UnsupportedProtocol("otro"), httpx.UnsupportedProtocol),
    ],
)
def test_transport_errors(error, expected):
    def handler(request):
        raise error

    with pytest.raises(expected):
        model_with(handler).chat(MESSAGES)


@pytest.mark.parametrize(
    "error, expected",
    [
        ({"code": "tool_use_failed", "message": "texto-de-groq"}, "Groq respondió 400 (tool_use_failed)"),
        ({"code": "con texto libre"}, "Groq respondió 400"),
        ("texto-de-groq", "Groq respondió 400"),
    ],
)
def test_400_keeps_only_a_plain_error_code(error, expected):
    def handler(request):
        return httpx.Response(400, json={"error": error})

    with pytest.raises(RuntimeError) as raised:
        model_with(handler).chat(MESSAGES)

    assert str(raised.value) == expected
