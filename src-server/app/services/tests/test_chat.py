import json
from datetime import date

import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.sqlite.initialize import initialize_database
from app.services.chat import (
    MAX_TOOL_CALLS,
    PROFESSIONAL_NOTICE,
    SYSTEM_PROMPT,
    reply_to_chat,
)
from app.services.chat_tools import GET_CATALOG_EXERCISES, GET_ROUTINE_FOR_DAY
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError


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


TODAY = date(2026, 12, 14)  # lunes


@pytest.fixture
def reader(tmp_path):
    database_path = tmp_path / "mango.db"
    initialize_database(database_path)
    return SqliteTrainingReader(database_path)


def ask(model, reader, text="hola"):
    return reply_to_chat(model, reader, [ChatMessage("user", text)], TODAY)


def catalog_call(**arguments):
    return ToolCall(GET_CATALOG_EXERCISES, arguments)


def routine_call(day="hoy"):
    return ToolCall(GET_ROUTINE_FOR_DAY, {"day": day})


def test_reply_puts_system_prompt_before_history(reader):
    history = [
        ChatMessage("user", "uno"),
        ChatMessage("assistant", "dos"),
        ChatMessage("user", "tres"),
    ]
    model = FakeChatModel()

    reply = reply_to_chat(model, reader, history, TODAY)

    assert SYSTEM_PROMPT.strip()
    system = ChatMessage("system", f"{SYSTEM_PROMPT} Hoy es lunes.")
    assert model.calls == [[system, *history]]
    assert reply == ChatMessage("assistant", "respuesta")


@pytest.mark.parametrize(
    "error", [ModelUnavailableError(), ModelNotFoundError("modelo")]
)
def test_reply_lets_model_errors_through(reader, error):
    with pytest.raises(type(error)):
        ask(FakeChatModel(error=error), reader)


def test_reply_without_tool_calls_uses_one_call(reader):
    model = FakeChatModel(ModelReply("texto del modelo"))

    reply = ask(model, reader)

    assert reply == ChatMessage("assistant", "texto del modelo")
    assert len(model.calls) == 1
    assert [tool.name for tool in model.tools[0]] == [
        GET_ROUTINE_FOR_DAY,
        GET_CATALOG_EXERCISES,
    ]


def test_tool_calls_then_final_call_without_tools(reader):
    calls = (routine_call(), catalog_call(muscle_group="pecho"))
    model = FakeChatModel(
        ModelReply("", calls),
        # Las llamadas de la segunda respuesta se ignoran.
        ModelReply("final", (routine_call(),)),
    )

    reply = ask(model, reader, "¿qué toca hoy?")

    assert reply == ChatMessage("assistant", "final")
    assert len(model.calls) == 2
    assert model.tools[1] == ()
    first, second = model.calls
    assert second[: len(first)] == first
    assistant, routine_result, catalog_result = second[len(first) :]
    assert assistant == ChatMessage("assistant", "", tool_calls=calls)
    assert (routine_result.role, routine_result.tool_name) == (
        "tool",
        GET_ROUTINE_FOR_DAY,
    )
    assert json.loads(routine_result.content) == {"dia": "lunes", "rutina": None}
    assert (catalog_result.role, catalog_result.tool_name) == (
        "tool",
        GET_CATALOG_EXERCISES,
    )
    assert json.loads(catalog_result.content)["total"] > 0


def test_at_most_four_tool_calls_executed(reader):
    calls = tuple(routine_call() for _ in range(MAX_TOOL_CALLS)) + (
        catalog_call(excluded_joints=["rodilla"]),
    )
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply = ask(model, reader)

    assert MAX_TOOL_CALLS == 4
    assert len(model.calls) == 2
    second = model.calls[1]
    assert [m.role for m in second].count("tool") == 4
    [assistant] = [m for m in second if m.tool_calls]
    assert assistant.tool_calls == calls[:4]
    # La quinta no se ejecutó: no hay aviso.
    assert reply.content == "final"


def test_notice_added_once_when_joints_avoided(reader):
    calls = (
        catalog_call(muscle_group="cuadriceps", excluded_joints=["rodilla"]),
        catalog_call(muscle_group="gluteos", excluded_joints=["rodilla"]),
    )
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply = ask(model, reader)

    assert PROFESSIONAL_NOTICE.strip()
    assert reply.content == f"final\n\n{PROFESSIONAL_NOTICE}"
    assert reply.content.count(PROFESSIONAL_NOTICE) == 1
    results = [m for m in model.calls[1] if m.role == "tool"]
    assert len(results) == 2
    for message in results:
        for exercise in json.loads(message.content)["ejercicios"]:
            assert "rodilla" not in exercise["articulaciones"]


@pytest.mark.parametrize(
    "call",
    [
        catalog_call(),
        catalog_call(excluded_joints=[]),
        catalog_call(excluded_joints=["valor-desconocido"]),
        routine_call(),
    ],
    ids=["sin_filtros", "lista_vacia", "no_ejecutada", "rutina"],
)
def test_no_notice_without_executed_joint_query(reader, call):
    model = FakeChatModel(ModelReply("", (call,)), ModelReply("final"))

    assert ask(model, reader).content == "final"


@pytest.mark.parametrize("content", ["", "  \n "], ids=["vacio", "espacios"])
def test_empty_final_reply_raises(reader, content):
    model = FakeChatModel(
        ModelReply("", (catalog_call(excluded_joints=["rodilla"]),)),
        ModelReply(content, (routine_call(),)),
    )

    with pytest.raises(RuntimeError) as raised:
        ask(model, reader, "me-duele-la-rodilla")

    assert "rodilla" not in str(raised.value)
    assert len(model.calls) == 2


def test_notice_copied_by_the_model_is_not_duplicated(reader):
    content = f"final\n\n{PROFESSIONAL_NOTICE}"
    model = FakeChatModel(
        ModelReply("", (catalog_call(excluded_joints=["rodilla"]),)),
        ModelReply(content),
    )

    reply = ask(model, reader)

    assert reply.content == content
    assert reply.content.count(PROFESSIONAL_NOTICE) == 1
