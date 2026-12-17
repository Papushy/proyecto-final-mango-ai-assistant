from datetime import date

import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import initialize_database
from app.services.data_model.model_reply import ModelReply

TODAY = date(2026, 12, 14)  # lunes


class FakeChatModel:
    """Devuelve las respuestas programadas, en orden."""

    def __init__(self, *replies, error=None):
        self.replies = list(replies) or [ModelReply("respuesta")]
        self.error = error
        self.calls = []
        self.tools = []

    def chat(self, messages, tools=()):
        self.calls.append(list(messages))
        self.tools.append(tuple(tools))
        if self.error:
            raise self.error
        return self.replies[len(self.calls) - 1]


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return path


@pytest.fixture
def reader(database_path):
    return SqliteTrainingReader(database_path)


@pytest.fixture
def writer(database_path):
    return SqliteTrainingWriter(database_path)
