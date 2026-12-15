import logging

import ollama
import pytest
from fastapi.testclient import TestClient

from app.application import create_app
from app.database.sqlite.initialize import initialize_database
from app.llm.model.ollama_chat import OllamaChatModel

CHAT_ID = "11111111-1111-4111-8111-111111111111"
SECRET_TEXT = "me-duele-la-rodilla-izquierda"


class CountingClient:
    """Cliente de `ollama` doble que informa de los tokens de cada llamada."""

    def __init__(self, *counts, error=None):
        self.counts = list(counts)
        self.error = error
        self.calls = 0

    def chat(self, **kwargs):
        self.calls += 1
        if self.error and self.calls > len(self.counts):
            raise self.error
        prompt, completion = self.counts[self.calls - 1]
        return ollama.ChatResponse(
            message=ollama.Message(role="assistant", content="respuesta"),
            prompt_eval_count=prompt,
            eval_count=completion,
        )


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return path


def make_client(database_path, client):
    app = create_app(
        chat_model=OllamaChatModel("modelo", client), database_path=database_path
    )
    return TestClient(app, raise_server_exceptions=False)


def post(client, **extra):
    body = {"messages": [{"role": "user", "content": SECRET_TEXT}], **extra}
    return client.post("/chat", json=body)


def test_new_chat_gets_an_id_and_its_usage_is_saved(database_path):
    client = make_client(database_path, CountingClient((120, 30)))

    response = post(client)

    chat_id = response.json()["chat_id"]
    usage = client.get(f"/usage/{chat_id}").json()
    assert usage["prompt_tokens"] == 120
    assert usage["completion_tokens"] == 30
    assert usage["total_tokens"] == 150
    assert usage["calls"] == 1


def test_same_chat_id_accumulates_and_total_covers_all_chats(database_path):
    client = make_client(
        database_path, CountingClient((100, 10), (200, 20), (5, 1))
    )

    post(client, chat_id=CHAT_ID)
    second = post(client, chat_id=CHAT_ID)
    other = post(client)

    assert second.json()["chat_id"] == CHAT_ID
    listing = client.get("/usage").json()
    assert listing["total"] == {
        "prompt_tokens": 305,
        "completion_tokens": 31,
        "total_tokens": 336,
        "calls": 3,
        "chat_count": 2,
    }
    by_id = {item["chat_id"]: item for item in listing["chats"]}
    assert by_id[CHAT_ID]["total_tokens"] == 330
    assert by_id[CHAT_ID]["calls"] == 2
    assert by_id[other.json()["chat_id"]]["total_tokens"] == 6


def test_usage_is_kept_after_restarting_the_app(database_path):
    post(make_client(database_path, CountingClient((10, 4))), chat_id=CHAT_ID)

    restarted = make_client(database_path, CountingClient())

    assert restarted.get("/usage").json()["total"]["total_tokens"] == 14


def test_usage_of_calls_before_a_failure_is_kept(database_path):
    client = make_client(
        database_path, CountingClient(error=ConnectionError("sin conexión"))
    )

    assert post(client, chat_id=CHAT_ID).status_code == 503

    assert client.get(f"/usage/{CHAT_ID}").status_code == 404


def test_unknown_or_invalid_chat_id(database_path):
    client = make_client(database_path, CountingClient())

    assert client.get(f"/usage/{CHAT_ID}").status_code == 404
    assert client.get("/usage/no-es-uuid").status_code == 422
    assert post(client, chat_id="no-es-uuid").status_code == 422


def test_empty_usage_listing(database_path):
    client = make_client(database_path, CountingClient())

    assert client.get("/usage").json() == {
        "total": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "calls": 0,
            "chat_count": 0,
        },
        "chats": [],
    }


def test_chat_still_replies_when_usage_cannot_be_saved(tmp_path, caplog):
    # Base sin crear: guardar el consumo falla, la respuesta no.
    app = create_app(
        chat_model=OllamaChatModel("modelo", CountingClient((1, 1))),
        database_path=tmp_path / "no-existe.db",
    )
    client = TestClient(app, raise_server_exceptions=False)

    with caplog.at_level(logging.WARNING):
        response = post(client)

    assert response.status_code == 200
    assert response.json()["message"]["content"] == "respuesta"
    assert SECRET_TEXT not in caplog.text


def test_usage_responses_never_carry_conversation_text(database_path):
    client = make_client(database_path, CountingClient((1, 1)))
    post(client, chat_id=CHAT_ID)

    assert SECRET_TEXT not in client.get("/usage").text
    assert SECRET_TEXT not in client.get(f"/usage/{CHAT_ID}").text
