import logging

import httpx
import ollama
import pytest
from fastapi.testclient import TestClient
from starlette import testclient as starlette_testclient

from app.application import create_app
from app.llm.model.ollama_chat import OllamaChatModel
from app.services.chat import SYSTEM_PROMPT
from app.services.data_model.chat_message import ChatMessage

SECRET_TEXT = "me-duele-la-rodilla-izquierda"


class FakeChatModel:
    def __init__(self, reply="respuesta del doble", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def chat(self, messages):
        self.calls.append(list(messages))
        if self.error:
            raise self.error
        return self.reply


class FailingClient:
    def __init__(self, error):
        self.error = error

    def chat(self, **kwargs):
        raise self.error


class ReplyingClient:
    def __init__(self, content):
        self.content = content

    def chat(self, **kwargs):
        return ollama.ChatResponse(
            message=ollama.Message(role="assistant", content=self.content)
        )


def user(content):
    return {"role": "user", "content": content}


def assistant(content):
    return {"role": "assistant", "content": content}


def conversation(length):
    """Conversación que alterna roles y termina siempre en `user`."""
    return [
        user(f"m{i}") if (length - i) % 2 == 1 else assistant(f"m{i}")
        for i in range(length)
    ]


@pytest.fixture
def model():
    return FakeChatModel()


@pytest.fixture
def client(model):
    return TestClient(create_app(chat_model=model))


def post(client, messages):
    return client.post("/chat", json={"messages": messages})


def test_chat_returns_model_reply(client):
    response = post(client, [user("¿Cómo hago una sentadilla?")])

    assert response.status_code == 200
    assert response.json() == {
        "message": {"role": "assistant", "content": "respuesta del doble"}
    }


def test_chat_sends_history_in_order(client, model):
    post(client, [user("uno"), assistant("dos"), user("tres")])

    assert model.calls == [
        [
            ChatMessage("system", SYSTEM_PROMPT),
            ChatMessage("user", "uno"),
            ChatMessage("assistant", "dos"),
            ChatMessage("user", "tres"),
        ]
    ]


def test_requests_do_not_share_history(client, model):
    post(client, [user("primera")])
    post(client, [user("segunda")])

    assert model.calls[1] == [
        ChatMessage("system", SYSTEM_PROMPT),
        ChatMessage("user", "segunda"),
    ]


def failing_ollama_client(error):
    chat_model = OllamaChatModel("modelo-configurado", FailingClient(error))
    return TestClient(create_app(chat_model=chat_model))


def test_ollama_down_returns_503(caplog):
    client = failing_ollama_client(ConnectionError("sin conexión"))

    with caplog.at_level(logging.DEBUG):
        response = post(client, [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert response.json()["detail"].strip()
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text


def test_missing_model_returns_503_with_model_name(caplog):
    client = failing_ollama_client(
        ollama.ResponseError("not found", status_code=404)
    )

    with caplog.at_level(logging.DEBUG):
        response = post(client, [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert "modelo-configurado" in response.json()["detail"]
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text


def test_message_limit(client, model):
    response = post(client, conversation(51))

    assert response.status_code == 422
    assert set(response.json()) == {"detail", "code"}
    assert response.json()["code"] == "conversation_limit"
    assert isinstance(response.json()["detail"], str)
    assert response.json()["detail"].strip()
    assert model.calls == []

    assert post(client, conversation(50)).status_code == 200
    assert len(model.calls[0]) == 51  # prompt de sistema y 50 mensajes


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"messages": []},
        {"messages": [{"role": "system", "content": SECRET_TEXT}]},
        {"messages": [{"role": "tool", "content": SECRET_TEXT}, user("hola")]},
        {"messages": [user("")]},
        {"messages": [{"role": "user"}]},
        {"messages": [user(SECRET_TEXT), assistant("vale")]},
        {"messages": [user("   ")]},
        {"messages": [user("\n")]},
        {"messages": [user(" \t\n "), assistant("vale"), user("hola")]},
    ],
    ids=[
        "sin_messages",
        "lista_vacia",
        "rol_system",
        "rol_desconocido",
        "content_vacio",
        "content_ausente",
        "ultimo_no_user",
        "content_solo_espacios",
        "content_solo_salto_de_linea",
        "blanco_antes_del_ultimo",
    ],
)
def test_invalid_body_returns_422(client, model, body):
    response = client.post("/chat", json=body)

    assert response.status_code == 422
    assert "code" not in response.json()
    assert model.calls == []

    # Un mensaje en blanco: `detail` nombra el campo y no repite lo enviado.
    for index, message in enumerate(body.get("messages", [])):
        content = message.get("content")
        if content and content.isspace():
            [error] = response.json()["detail"]
            assert set(error) == {"loc", "msg", "type"}
            assert error["loc"] == ["body", "messages", index, "content"]
            assert content not in error["msg"]
            assert content not in response.text


@pytest.mark.parametrize(
    "content, content_type",
    [
        (f'{{"messages": [{{"role": "x", "content": "{SECRET_TEXT}"}}]}}', None),
        (f'{{"messages": "{SECRET_TEXT}"}}', None),
        (f'{{"messages": [{{"content": "{SECRET_TEXT}"}}]}}', None),
        (
            f'{{"messages": [{{"role": "{SECRET_TEXT}", "content": "a"}}]}}',
            None,
        ),
        (f'{{"messages": ["{SECRET_TEXT}"', None),
        (SECRET_TEXT, "text/plain"),
    ],
    ids=[
        "rol_invalido",
        "messages_no_lista",
        "sin_rol",
        "texto_en_rol",
        "json_roto",
        "no_json",
    ],
)
def test_validation_error_does_not_echo_input(
    client, model, caplog, content, content_type
):
    with caplog.at_level(logging.DEBUG):
        response = client.post(
            "/chat",
            content=content,
            headers={"content-type": content_type or "application/json"},
        )

    assert response.status_code == 422
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text
    for error in response.json()["detail"]:
        assert set(error) == {"loc", "msg", "type"}
    assert model.calls == []


def test_content_with_surrounding_spaces_is_kept(client, model):
    content = "  \t¿Cómo hago una sentadilla?\n  "

    response = post(client, [user(content)])

    assert response.status_code == 200
    assert model.calls[0][1:] == [ChatMessage("user", content)]


def test_test_client_uses_httpx2():
    assert starlette_testclient.httpx.__name__ == "httpx2"
    # `httpx` sigue instalado para el adaptador de Ollama.
    assert httpx.__name__ == "httpx"


def test_extra_fields_are_not_sent_to_model(client, model):
    response = client.post(
        "/chat",
        json={
            "messages": [{**user("hola"), "name": "Ana", "images": ["x"]}],
            "model": "otro",
        },
    )

    assert response.status_code == 200
    assert model.calls[0][1:] == [ChatMessage("user", "hola")]


def test_unexpected_model_error_returns_500(caplog):
    error = ollama.ResponseError("causa interna", status_code=500)
    app = create_app(chat_model=OllamaChatModel("m", FailingClient(error)))

    with caplog.at_level(logging.DEBUG):
        response = post(
            TestClient(app, raise_server_exceptions=False), [user(SECRET_TEXT)]
        )

    assert response.status_code == 500
    assert "causa interna" not in response.text
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text

    # La excepción llega al servidor (que la registra) sin los mensajes.
    with pytest.raises(ollama.ResponseError) as raised:
        post(TestClient(app), [user(SECRET_TEXT)])
    assert SECRET_TEXT not in str(raised.value)


@pytest.mark.parametrize(
    "error",
    [httpx.ReadError("corte"), httpx.RemoteProtocolError("corte")],
    ids=["red", "protocolo_remoto"],
)
def test_connection_cut_returns_503(caplog, error):
    stopped = post(
        failing_ollama_client(ConnectionError("sin conexión")), [user("hola")]
    )

    with caplog.at_level(logging.DEBUG):
        response = post(failing_ollama_client(error), [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert response.json()["detail"].strip()
    # El mismo `detail` que con Ollama parado.
    assert response.json() == stopped.json()
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text


@pytest.mark.parametrize(
    "content", [None, "", "  \n\t "], ids=["ausente", "vacio", "espacios"]
)
def test_empty_model_reply_returns_500(caplog, content):
    app = create_app(
        chat_model=OllamaChatModel("m", ReplyingClient(content))
    )

    with caplog.at_level(logging.DEBUG):
        response = post(
            TestClient(app, raise_server_exceptions=False), [user(SECRET_TEXT)]
        )

    assert response.status_code == 500
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text

    # La causa llega al servidor (que la registra) sin los mensajes.
    with pytest.raises(RuntimeError) as raised:
        post(TestClient(app), [user(SECRET_TEXT)])
    assert str(raised.value).strip()
    assert SECRET_TEXT not in str(raised.value)
