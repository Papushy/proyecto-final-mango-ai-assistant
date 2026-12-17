import json

import pytest

from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.services.chat.prompts import SYSTEM_PROMPT
from app.services.chat.reply import MAX_TOOL_CALLS, reply_to_chat
from app.services.chat_tools.definitions import (
    GET_CATALOG_EXERCISES,
    GET_ROUTINE_FOR_DAY,
)
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes.tool_names import WRITE_TOOLS
from app.services.tests.conftest import TODAY, FakeChatModel


def ask(model, reader, writer, text="hola"):
    return reply_to_chat(model, reader, writer, [ChatMessage("user", text)], TODAY, PendingChanges())


def catalog_call(**arguments):
    return ToolCall(GET_CATALOG_EXERCISES, arguments)


def routine_call(day="hoy"):
    return ToolCall(GET_ROUTINE_FOR_DAY, {"day": day})


def test_reply_puts_system_prompt_before_history(reader, writer):
    history = [
        ChatMessage("user", "uno"),
        ChatMessage("assistant", "dos"),
        ChatMessage("user", "tres"),
    ]
    model = FakeChatModel()

    reply = reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    assert SYSTEM_PROMPT.strip()
    system = ChatMessage("system", f"{SYSTEM_PROMPT} Hoy es lunes.")
    assert model.calls == [[system, *history]]
    assert reply == ChatMessage("assistant", "respuesta")


@pytest.mark.parametrize(
    "error", [ModelUnavailableError(), ModelNotFoundError("modelo")]
)
def test_reply_lets_model_errors_through(reader, writer, error):
    with pytest.raises(type(error)):
        ask(FakeChatModel(error=error), reader, writer)


def test_reply_without_tool_calls_uses_one_call(reader, writer):
    model = FakeChatModel(ModelReply("texto del modelo"))

    reply = ask(model, reader, writer)

    assert reply == ChatMessage("assistant", "texto del modelo")
    assert len(model.calls) == 1
    assert [tool.name for tool in model.tools[0]] == [
        GET_ROUTINE_FOR_DAY,
        GET_CATALOG_EXERCISES,
        *WRITE_TOOLS,
    ]


def test_tool_calls_then_final_call_without_tools(reader, writer):
    calls = (routine_call(), catalog_call(muscle_group="pecho"))
    model = FakeChatModel(
        ModelReply("", calls),
        # Las llamadas de la segunda respuesta se ignoran.
        ModelReply("final", (routine_call(),)),
    )

    reply = ask(model, reader, writer, "¿qué toca hoy?")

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


def test_at_most_four_tool_calls_executed(reader, writer):
    calls = tuple(routine_call() for _ in range(MAX_TOOL_CALLS)) + (
        catalog_call(excluded_joints=["rodilla"]),
    )
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply = ask(model, reader, writer)

    assert MAX_TOOL_CALLS == 4
    assert len(model.calls) == 2
    second = model.calls[1]
    assert [m.role for m in second].count("tool") == 4
    [assistant] = [m for m in second if m.tool_calls]
    assert assistant.tool_calls == calls[:4]
    # La quinta no se ejecutó: no hay aviso.
    assert reply.content == "final"


def test_notice_added_once_when_joints_avoided(reader, writer):
    calls = (
        catalog_call(muscle_group="cuadriceps", excluded_joints=["rodilla"]),
        catalog_call(muscle_group="gluteos", excluded_joints=["rodilla"]),
    )
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply = ask(model, reader, writer)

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
def test_no_notice_without_executed_joint_query(reader, writer, call):
    model = FakeChatModel(ModelReply("", (call,)), ModelReply("final"))

    assert ask(model, reader, writer).content == "final"


@pytest.mark.parametrize("content", ["", "  \n "], ids=["vacio", "espacios"])
def test_empty_final_reply_raises(reader, writer, content):
    model = FakeChatModel(
        ModelReply("", (catalog_call(excluded_joints=["rodilla"]),)),
        ModelReply(content, (routine_call(),)),
    )

    with pytest.raises(RuntimeError) as raised:
        ask(model, reader, writer, "me-duele-la-rodilla")

    assert "rodilla" not in str(raised.value)
    assert len(model.calls) == 2


def test_notice_copied_by_the_model_is_not_duplicated(reader, writer):
    content = f"final\n\n{PROFESSIONAL_NOTICE}"
    model = FakeChatModel(
        ModelReply("", (catalog_call(excluded_joints=["rodilla"]),)),
        ModelReply(content),
    )

    reply = ask(model, reader, writer)

    assert reply.content == content
    assert reply.content.count(PROFESSIONAL_NOTICE) == 1
