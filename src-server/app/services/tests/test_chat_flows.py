from datetime import date

import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import initialize_database
from app.services.chat import PROFESSIONAL_NOTICE, reply_to_chat
from app.services.chat_flows import NO_ROUTINES, OPEN_FLOW
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.data_model.training import RoutineDetail, RoutineExercise
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes import PROPOSAL_PREFIX, WRITE_TOOLS

TODAY = date(2026, 12, 14)  # lunes


class FakeChatModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.tools = []

    def chat(self, messages, tools=()):
        self.calls.append(list(messages))
        self.tools.append([tool.name for tool in tools])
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


def save(writer, weekday):
    exercise = RoutineExercise("Flexiones", 3, 10, None)
    writer.save_routine(RoutineDetail(weekday, "Empuje", (exercise,)), replace=False)


def ask(model, reader, writer, messages, **options):
    history = [ChatMessage("user", m) if isinstance(m, str) else m for m in messages]
    return reply_to_chat(
        model, reader, writer, history, TODAY, PendingChanges(), **options
    )


def opening(**arguments):
    return ModelReply("", (ToolCall(OPEN_FLOW, arguments),))


def test_without_intent_the_message_is_answered_as_usual(reader, writer):
    model = FakeChatModel(ModelReply("no"), ModelReply("Una respuesta normal"))

    reply = ask(model, reader, writer, ["¿qué es el RPE?"], detect_intent=True)

    assert reply == ChatMessage("assistant", "Una respuesta normal")
    assert model.tools[0] == [OPEN_FLOW]
    assert set(WRITE_TOOLS) <= set(model.tools[1])


def test_recommendation_opens_a_locked_flow_with_one_model_call(reader, writer):
    model = FakeChatModel(opening(intent="recommend"))

    reply = ask(model, reader, writer, ["hazme una rutina"], detect_intent=True)

    assert reply.flow == ChatFlow("recommend", "confirm")
    assert len(model.calls) == 1


@pytest.mark.parametrize("intent", ["modify", "delete", "adapt"])
@pytest.mark.parametrize("day", [None, "viernes"])
def test_missing_or_empty_day_offers_days_with_routine(reader, writer, intent, day):
    save(writer, "miercoles")
    save(writer, "lunes")
    model = FakeChatModel(opening(intent=intent, day=day))

    reply = ask(model, reader, writer, ["cambia mi rutina"], detect_intent=True)

    assert reply.flow == ChatFlow(intent, "confirm", None, ("lunes", "miercoles"))


@pytest.mark.parametrize("day", ["lunes", "hoy"])
def test_known_day_needs_no_dropdown(reader, writer, day):
    save(writer, "lunes")
    model = FakeChatModel(opening(intent="delete", day=day))

    reply = ask(model, reader, writer, ["borra la de hoy"], detect_intent=True)

    assert reply.flow == ChatFlow("delete", "confirm", "lunes")


def test_without_routines_no_flow_opens(reader, writer):
    model = FakeChatModel(opening(intent="delete"))

    reply = ask(model, reader, writer, ["borra mi rutina"], detect_intent=True)

    assert reply == ChatMessage("assistant", NO_ROUTINES)


def test_opening_after_mentioning_pain_keeps_the_notice(reader, writer):
    model = FakeChatModel(opening(intent="recommend"))

    reply = ask(
        model,
        reader,
        writer,
        ["me duele la rodilla, hazme una rutina"],
        detect_intent=True,
    )

    assert reply.content.startswith(PROFESSIONAL_NOTICE)
    assert reply.flow is not None


def test_open_flow_continues_by_text_with_write_tools(reader, writer):
    save(writer, "lunes")
    model = FakeChatModel(ModelReply("no"), ModelReply("¿Qué cambio quieres?"))

    reply = ask(
        model,
        reader,
        writer,
        ["cambia mi rutina"],
        flow=ChatFlow("modify", "text", "lunes"),
    )

    assert reply.flow == ChatFlow("modify", "text", "lunes")
    assert set(WRITE_TOOLS) <= set(model.tools[1])
    assert OPEN_FLOW not in model.tools[1]
    assert "del lunes" in model.calls[1][0].content


def test_applied_change_closes_the_flow(reader, writer):
    save(writer, "lunes")
    pending = PendingChanges()
    delete = ModelReply(
        "", (ToolCall("delete_routine", {"routine": "lunes"}),)
    )
    model = FakeChatModel(delete, ModelReply("Revisa el cambio"))
    flow = ChatFlow("delete", "text", "lunes")
    history = [ChatMessage("user", "bórrala")]
    proposal = reply_to_chat(
        model, reader, writer, history, TODAY, pending, flow=flow
    )
    assert PROPOSAL_PREFIX in proposal.content
    assert proposal.flow == flow

    applied = reply_to_chat(
        model,
        reader,
        writer,
        [*history, proposal, ChatMessage("user", "sí")],
        TODAY,
        pending,
        detect_intent=False,
        flow=flow,
    )

    assert applied.flow is None
    assert reader.get_routines() == []
