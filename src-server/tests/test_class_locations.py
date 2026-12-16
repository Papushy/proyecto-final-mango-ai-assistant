from dataclasses import is_dataclass

from app.api.model.chat import ChatRequest, ChatResponse, MessageIn, MessageOut
from app.database.data_model.chat_usage import ChatUsageRow, TotalUsageRow
from app.database.data_model.exercise import Exercise
from app.database.data_model.routine import Routine
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.model.sqlite_usage_store import SqliteUsageStore
from app.llm.model.ollama_chat import OllamaChatModel
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import (
    ModelReply,
    ToolDefinition,
    ToolResult,
)
from app.services.data_model.routines import ExerciseData, RoutineData
from app.services.data_model.token_usage import ChatUsage, TokenUsage, UsageSummary
from app.domain.data_model.training import (
    CatalogExerciseSummary,
    CatalogFilters,
    RoutineDetail,
    RoutineExercise,
)
from app.services.model.chat_model import ChatModel
from app.services.model.chat_service import ChatService
from app.services.model.routine_service import RoutineService
from app.services.model.usage_service import UsageService
from app.services.model.errors import (
    ExerciseNotFoundError,
    ModelNotFoundError,
    ModelUnavailableError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)
from app.services.model.metered_chat_model import MeteredChatModel
from app.services.model.pending_changes import PendingChanges
from app.domain.model.training_reader import TrainingReader
from app.services.model.usage_store import UsageStore
from app.domain.model.training_writer import TrainingWriter


def test_dataclasses_and_other_classes_live_in_their_folders():
    dataclasses = {
        Routine: "app.database.data_model",
        Exercise: "app.database.data_model",
        ChatUsageRow: "app.database.data_model",
        TotalUsageRow: "app.database.data_model",
        ExerciseData: "app.services.data_model",
        RoutineData: "app.services.data_model",
        ChatMessage: "app.services.data_model",
        ToolCall: "app.services.data_model",
        ToolDefinition: "app.services.data_model",
        ModelReply: "app.services.data_model",
        ToolResult: "app.services.data_model",
        RoutineExercise: "app.domain.data_model",
        RoutineDetail: "app.domain.data_model",
        CatalogExerciseSummary: "app.domain.data_model",
        CatalogFilters: "app.domain.data_model",
        TokenUsage: "app.services.data_model",
        ChatUsage: "app.services.data_model",
        UsageSummary: "app.services.data_model",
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
        TrainingReader: "app.domain.model",
        SqliteTrainingReader: "app.database.model",
        TrainingWriter: "app.domain.model",
        SqliteTrainingWriter: "app.database.model",
        UsageStore: "app.services.model",
        SqliteUsageStore: "app.database.model",
        MeteredChatModel: "app.services.model",
        PendingChanges: "app.services.model",
        ChatService: "app.services.model",
        RoutineService: "app.services.model",
        UsageService: "app.services.model",
        RoutineDayTakenError: "app.domain.model",
        RoutineNotFoundError: "app.domain.model",
        ExerciseNotFoundError: "app.domain.model",
    }

    for cls, package in dataclasses.items():
        assert is_dataclass(cls)
        assert cls.__module__.startswith(package)

    for cls, package in other_classes.items():
        assert not is_dataclass(cls)
        assert cls.__module__.startswith(package)
