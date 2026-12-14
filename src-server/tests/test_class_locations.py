from dataclasses import is_dataclass

from app.api.model.chat import ChatRequest, ChatResponse, MessageIn, MessageOut
from app.database.data_model.exercise import Exercise
from app.database.data_model.routine import Routine
from app.llm.model.ollama_chat import OllamaChatModel
from app.services.data_model.chat_message import ChatMessage
from app.services.model.chat_model import ChatModel
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError


def test_dataclasses_and_other_classes_live_in_their_folders():
    dataclasses = {
        Routine: "app.database.data_model",
        Exercise: "app.database.data_model",
        ChatMessage: "app.services.data_model",
    }
    other_classes = {
        MessageIn: "app.api.model",
        ChatRequest: "app.api.model",
        MessageOut: "app.api.model",
        ChatResponse: "app.api.model",
        ChatModel: "app.services.model",
        ModelUnavailableError: "app.services.model",
        ModelNotFoundError: "app.services.model",
        OllamaChatModel: "app.llm.model",
    }

    for cls, package in dataclasses.items():
        assert is_dataclass(cls)
        assert cls.__module__.startswith(package)

    for cls, package in other_classes.items():
        assert not is_dataclass(cls)
        assert cls.__module__.startswith(package)
