from datetime import date

import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import initialize_database
from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.services.chat import reply_to_chat
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.model.pending_changes import PendingChanges
from app.services.routine_review import (
    DISCARDED,
    FINISHED,
    KEPT,
    NOT_APPLIED,
    PERMANENT_QUESTION,
    QUESTION,
    SKIPPED,
    decide_change,
)

TODAY = date(2026, 12, 14)  # lunes


class FakeChatModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, messages, tools=()):
        self.calls.append(list(messages))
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
    writer = SqliteTrainingWriter(database_path)
    exercises = tuple(
        RoutineExercise(name, 3, 10, None)
        for name in ("Curl con barra", "Flexiones", "Remo con barra")
    )
    writer.save_routine(RoutineDetail("lunes", "Torso", exercises), replace=False)
    return writer


def edit(name, new_name, **values):
    return ToolCall(
        "edit_exercise",
        {"routine": "lunes", "exercise": name, "name": new_name, **values},
    )


def delete(name):
    return ToolCall("delete_exercise", {"routine": "lunes", "exercise": name})


def modify(reader, writer, *calls, text="cambia las series, reps y peso", model=None):
    model = model or FakeChatModel(ModelReply("", calls))
    return reply_to_chat(
        model,
        reader,
        writer,
        [ChatMessage("user", text)],
        TODAY,
        PendingChanges(),
        flow=ChatFlow("modify", "text", "lunes"),
    )


def names(reader):
    routine = reader.get_routine_for_weekday("lunes")
    return [exercise.name for exercise in routine.exercises]


def answer(reader, writer, reply, accept):
    return decide_change(reader, writer, TODAY, reply.flow, accept)


def test_first_change_is_asked_alone_and_nothing_is_saved(reader, writer):
    reply = modify(
        reader,
        writer,
        edit("Curl con barra", "Curl martillo"),
        delete("Flexiones"),
    )

    assert reply.content == (
        "Vas a cambiar en la rutina del lunes de bíceps, pecho y espalda: "
        "Curl con barra: 3 series x 10 repeticiones, sin peso por "
        "Curl martillo: sin series ni repeticiones, sin peso. "
        f"{QUESTION}"
    )
    assert reply.flow.step == "review"
    assert len(reply.flow.changes) == 2
    assert names(reader) == ["Curl con barra", "Flexiones", "Remo con barra"]


def test_accept_first_and_reject_second(reader, writer):
    first = modify(
        reader,
        writer,
        edit("Curl con barra", "Curl martillo"),
        delete("Flexiones"),
    )

    second = answer(reader, writer, first, True)
    assert "Cambio guardado:" in second.content
    assert QUESTION in second.content

    last = answer(reader, writer, second, False)
    assert last.content == f"{DISCARDED}\n\n{FINISHED}"
    assert last.flow is None
    assert names(reader) == ["Curl martillo", "Flexiones", "Remo con barra"]


def test_several_deletions_remove_the_requested_exercises(reader, writer):
    reply = modify(reader, writer, delete("Curl con barra"), delete("Flexiones"))

    while reply.flow is not None:
        reply = answer(reader, writer, reply, True)

    assert names(reader) == ["Remo con barra"]


def test_weight_not_given_is_kept(reader, writer):
    writer.edit_exercise("lunes", 1, RoutineExercise("Curl con barra", 3, 10, 20))

    reply = modify(reader, writer, edit("Curl con barra", "Curl con barra", sets=4))
    answer(reader, writer, reply, True)

    saved = reader.get_routine_for_weekday("lunes").exercises[0]
    assert (saved.sets, saved.reps, saved.weight_kg) == (4, 10, 20)


def test_values_sent_as_text_are_understood(reader, writer):
    change = edit(
        "Curl con barra", "Curl con barra", sets="5", weight_kg="None"
    )

    reply = modify(reader, writer, change)

    arguments = reply.flow.changes[0].arguments
    assert (arguments["sets"], arguments["weight_kg"]) == (5, None)


def test_invalid_change_is_reported_and_the_rest_are_asked(reader, writer):
    reply = modify(reader, writer, delete("Sentadilla"), delete("Flexiones"))

    assert reply.content.startswith(f"{SKIPPED}\n\n")
    assert len(reply.flow.changes) == 1


def test_without_valid_changes_the_model_answers(reader, writer):
    model = FakeChatModel(
        ModelReply("", (delete("Sentadilla"),)), ModelReply("¿Cuál quitas?")
    )

    reply = modify(reader, writer, model=model)

    assert reply.content == "¿Cuál quitas?"
    assert reply.flow == ChatFlow("modify", "text", "lunes")


def test_changes_proposed_by_the_chat_call_are_also_reviewed(reader, writer):
    model = FakeChatModel(
        ModelReply("no"),
        ModelReply("", (delete("Flexiones"),)),
    )

    reply = modify(reader, writer, model=model)

    assert reply.flow.step == "review"


def test_the_model_sees_the_saved_routine(reader, writer):
    model = FakeChatModel(ModelReply("no"), ModelReply("¿Qué cambio?"))

    modify(reader, writer, model=model)

    assert "1. Curl con barra" in model.calls[0][0].content


def test_change_that_no_longer_applies_is_not_saved(reader, writer):
    reply = modify(reader, writer, delete("Flexiones"))
    writer.delete_routine("lunes")

    last = answer(reader, writer, reply, True)

    assert last.content == f"{NOT_APPLIED}\n\n{FINISHED}"


def test_declared_pain_keeps_the_notice_and_blocks_unsafe_changes(
    reader, writer
):
    reply = modify(
        reader,
        writer,
        edit("Curl con barra", "Flexiones"),
        delete("Flexiones"),
        text="me duele la muñeca, cambia mi rutina",
    )

    assert reply.content.startswith(PROFESSIONAL_NOTICE)
    assert [change.tool for change in reply.flow.changes] == ["delete_exercise"]


def adapt(reader, *calls, text="la del lunes sin flexiones", model=None):
    model = model or FakeChatModel(ModelReply("", calls))
    return reply_to_chat(
        model,
        reader,
        None,
        [ChatMessage("user", text)],
        TODAY,
        PendingChanges(),
        flow=ChatFlow("adapt", "text", "lunes"),
    )


def test_adjusted_routine_is_shown_without_saving(reader, writer):
    reply = adapt(
        reader,
        delete("Flexiones"),
        edit("Curl con barra", "Curl con barra", sets=2),
    )

    assert "Curl con barra: 2 series" in reply.content
    assert "Flexiones" not in reply.content
    assert reply.content.endswith(PERMANENT_QUESTION)
    assert reply.flow.step == "offer"
    assert names(reader) == ["Curl con barra", "Flexiones", "Remo con barra"]


def test_rejecting_the_offer_keeps_the_routine(reader, writer):
    offer = adapt(reader, delete("Flexiones"))

    reply = answer(reader, writer, offer, False)

    assert (reply.content, reply.flow) == (KEPT, None)
    assert "Flexiones" in names(reader)


def test_accepting_the_offer_asks_for_each_change(reader, writer):
    offer = adapt(reader, delete("Flexiones"), delete("Curl con barra"))

    first = answer(reader, writer, offer, True)
    assert first.flow.step == "review"
    assert len(names(reader)) == 3

    second = answer(reader, writer, first, True)
    answer(reader, writer, second, False)
    assert names(reader) == ["Curl con barra", "Remo con barra"]


def test_adjustment_never_renames_the_routine(reader, writer):
    rename = ToolCall("edit_routine", {"name": "Otra"})
    model = FakeChatModel(
        ModelReply("", (rename,)), ModelReply("¿Qué ajusto?")
    )

    reply = adapt(reader, model=model)

    assert reply.content == "¿Qué ajusto?"


def test_adjustment_drops_exercises_loading_a_painful_joint(reader, writer):
    model = FakeChatModel(ModelReply("no"), ModelReply("Vale"))

    reply = adapt(reader, text="me duele la muñeca", model=model)

    assert reply.content.startswith(PROFESSIONAL_NOTICE)
    assert reply.flow.step == "offer"
    assert "Flexiones" not in reply.content
