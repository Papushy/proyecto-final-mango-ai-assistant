import httpx
from fastapi.testclient import TestClient

from app.application import create_app
from app.llm.model.groq_chat import GroqChatModel
from app.services.data_model.model_reply import ModelReply
from app.services.model.rate_limiter import RateLimiter


class Model:
    calls = 0

    def chat(self, messages, tools=()):
        self.calls += 1
        return ModelReply("Hola")


class Recorder:
    def __init__(self):
        self.events = []

    def record(self, event):
        self.events.append(event)


def body(content="hola", **extra):
    return {"messages": [{"role": "user", "content": content}], **extra}


def test_long_message_is_rejected_without_calling_the_model(database_path):
    model, recorder = Model(), Recorder()
    client = TestClient(create_app(model, database_path, telemetry=recorder))

    response = client.post("/chat", json=body("x" * 2001, telemetry_consent=True))

    assert response.status_code == 422
    assert response.json()["code"] == "message_too_long"
    assert "xxx" not in response.text
    assert model.calls == 0
    assert [e.error_code for e in recorder.events] == ["message_too_long"]


def test_long_assistant_history_is_accepted(database_path):
    client = TestClient(create_app(Model(), database_path))
    messages = [
        {"role": "assistant", "content": "x" * 3000},
        {"role": "user", "content": "x" * 2000},
    ]

    assert client.post("/chat", json={"messages": messages}).status_code == 200


def test_eleventh_request_in_a_minute_is_rejected(database_path):
    model, recorder = Model(), Recorder()
    client = TestClient(create_app(model, database_path, telemetry=recorder))
    for _ in range(10):
        assert client.post("/chat", json=body()).status_code == 200

    response = client.post("/chat", json=body(telemetry_consent=True))

    assert response.status_code == 429
    assert model.calls == 10
    assert [e.error_code for e in recorder.events] == ["rate_limited"]


def test_requests_are_allowed_again_after_a_minute():
    now = [0.0]
    limiter = RateLimiter(lambda: now[0])
    assert all(limiter.allow() for _ in range(10))
    assert not limiter.allow()

    now[0] = 60.0

    assert limiter.allow()


def test_slow_model_returns_504(database_path):
    class SlowClient:
        def post(self, *_, **__):
            raise httpx.ReadTimeout("tarde")

    model = GroqChatModel("un-modelo", "clave", SlowClient())
    client = TestClient(create_app(model, database_path))

    assert client.post("/chat", json=body()).status_code == 504
