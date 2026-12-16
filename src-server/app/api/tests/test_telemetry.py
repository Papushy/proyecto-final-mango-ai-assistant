import pytest
from fastapi.testclient import TestClient

from app.application import create_app, telemetry_from_environment, with_env_file
from app.services.data_model.model_reply import ModelReply
from app.services.model.errors import ModelUnavailableError
from app.telemetry.model.posthog_telemetry import NoTelemetry, PosthogTelemetry

SECRET_TEXT = "me duele la rodilla"


class Model:
    def __init__(self, reply):
        self.reply = reply

    def chat(self, messages, tools):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


class Recorder:
    def __init__(self):
        self.events = []

    def record(self, event):
        self.events.append(event)


def client_for(path, reply):
    recorder = Recorder()
    app = create_app(Model(reply), path, telemetry=recorder)
    return TestClient(app), recorder


def body(**extra):
    return {"messages": [{"role": "user", "content": SECRET_TEXT}], **extra}


def test_nothing_is_recorded_without_consent(database_path):
    client, recorder = client_for(database_path, ModelReply("Hola"))
    assert client.post("/chat", json=body()).status_code == 200
    assert recorder.events == []


def test_completed_request_is_recorded_without_text(database_path):
    client, recorder = client_for(database_path, ModelReply("Hola"))
    client.post("/chat", json=body(telemetry_consent=True))
    [event] = recorder.events
    assert (event.outcome, event.action, event.error_code) == ("completed", "chat", None)
    assert event.duration_ms >= 0
    assert SECRET_TEXT not in repr(event)


def test_failed_request_is_recorded_with_its_code(database_path):
    client, recorder = client_for(database_path, ModelUnavailableError())
    assert client.post("/chat", json=body(telemetry_consent=True)).status_code == 503
    [event] = recorder.events
    assert (event.outcome, event.error_code) == ("failed", "model_unavailable")


def test_rejected_change_is_recorded_as_cancelled(database_path):
    client, recorder = client_for(database_path, ModelReply("Hola"))
    change = {"tool": "delete_exercise", "arguments": {}}
    response = client.post(
        "/chat/changes",
        json={"intent": "modify", "accept": False, "changes": [change],
              "telemetry_consent": True},
    )
    assert response.status_code == 200
    [event] = recorder.events
    assert (event.outcome, event.action) == ("cancelled", "modify")


def test_without_key_there_is_no_telemetry():
    assert isinstance(telemetry_from_environment({}), NoTelemetry)


def test_only_eu_hosts_are_allowed():
    with pytest.raises(ValueError):
        telemetry_from_environment(
            {"MANGO_POSTHOG_KEY": "k", "MANGO_POSTHOG_HOST": "https://us.i.posthog.com"}
        )


def test_payload_only_carries_allowed_properties():
    from posthog import Posthog

    from app.services.data_model.agent_event import AgentEvent
    from app.telemetry.model import posthog_telemetry

    sent = []

    def client_class(key, **options):
        allow = options.pop("before_send")

        def capture_only(message):
            sent.append(allow(message))
            return None

        return Posthog(key, send=False, before_send=capture_only, **options)

    PosthogTelemetry("k", "https://eu.i.posthog.com", client_class).record(
        AgentEvent("chat", duration_ms=5)
    )
    [message] = sent
    assert message["event"] == posthog_telemetry.EVENT_NAME
    assert set(message["properties"]) <= posthog_telemetry.ALLOWED_PROPERTIES
    assert message["options"] == {"process_person_profile": False}


def test_env_file_only_gives_posthog_variables(tmp_path):
    path = tmp_path / ".env"
    path.write_text("MANGO_POSTHOG_KEY=del_fichero\nFORGE_TOKEN=secreto\n")

    assert with_env_file({}, path) == {"MANGO_POSTHOG_KEY": "del_fichero"}
    assert with_env_file({"MANGO_POSTHOG_KEY": "del_entorno"}, path) == {
        "MANGO_POSTHOG_KEY": "del_entorno"
    }
    assert with_env_file({}, tmp_path / "no_existe") == {}
