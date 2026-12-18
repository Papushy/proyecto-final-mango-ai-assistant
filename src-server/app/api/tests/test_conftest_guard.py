import pytest
from fastapi.testclient import TestClient

from app.application import create_app
from app.llm.model.groq_chat import GroqChatModel


def test_app_without_database_path_is_refused():
    with pytest.raises(AssertionError, match="database_path"):
        client = TestClient(
            create_app(chat_model=GroqChatModel("modelo", "clave", object())),
            raise_server_exceptions=True,
        )
        client.get("/routines")


def test_guard_message_names_a_fixture_that_exists(database_path):
    assert database_path.exists()
