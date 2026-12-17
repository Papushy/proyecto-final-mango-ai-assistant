import json

import pytest

from app.domain.joint_safety import PROFESSIONAL_NOTICE, joints_to_avoid
from app.services.chat.reply import reply_to_chat
from app.services.chat_tools.definitions import GET_CATALOG_EXERCISES
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes.confirmation import PROPOSAL_PREFIX
from app.services.routine_changes.tool_names import SAVE_ROUTINE
from app.services.tests.conftest import TODAY, FakeChatModel


def catalog_call(**arguments):
    return ToolCall(GET_CATALOG_EXERCISES, arguments)


INTERVIEW = (
    ChatMessage("user", "créame una rutina"),
    ChatMessage("assistant", "¿Grupos, material, nivel y articulación a evitar?"),
    ChatMessage("user", "espalda y bíceps, pesas y barra, intermedio, hombros"),
)
UNSAFE = "Dominadas: 3 series x 8 repeticiones\nCurl con barra: 3x10"
SAFE = "Curl con barra: 3 series x 10 repeticiones"


def interview(model, reader, writer, messages=INTERVIEW):
    return reply_to_chat(
        model, reader, writer, list(messages), TODAY, PendingChanges()
    )


def test_unsafe_proposal_without_catalog_is_corrected(reader, writer):
    model = FakeChatModel(ModelReply(UNSAFE), ModelReply(SAFE))

    reply = interview(model, reader, writer)

    assert reply.content == f"{PROFESSIONAL_NOTICE}\n\n{SAFE}"
    assert "Dominadas" not in model.calls[0][0].content


@pytest.mark.parametrize(
    "content",
    [
        UNSAFE,
        "Jalones: 3x10",
        "Puedes hacer jalón al pecho",
        "1. Curl con barra: 3x10\n2. Jumbo row",
    ],
)
def test_insisting_model_gets_the_server_list(reader, writer, content):
    model = FakeChatModel(ModelReply(content), ModelReply(content))

    reply = interview(model, reader, writer)

    assert reply.content.startswith(PROFESSIONAL_NOTICE)
    assert "Curl con barra" in reply.content
    for name in ("Dominadas", "Jalón", "Jalones", "Jumbo"):
        assert name not in reply.content


def test_catalog_call_without_joints_is_filtered(reader, writer):
    model = FakeChatModel(
        ModelReply("", (catalog_call(muscle_group="espalda"),)),
        ModelReply("No hay ejercicios de espalda admitidos."),
    )

    reply = interview(model, reader, writer)

    assert json.loads(model.calls[1][-1].content)["total"] == 0
    assert reply.content.startswith(PROFESSIONAL_NOTICE)


@pytest.mark.parametrize(
    "exercise, saved",
    [("Curl con barra", True), ("Dominadas", False), ("Jalones", False)],
)
def test_save_after_declaring_a_joint(reader, writer, exercise, saved):
    call = ToolCall(
        SAVE_ROUTINE,
        {
            "day": "lunes",
            "name": "Tirón",
            "exercises": [{"name": exercise, "sets": 3, "reps": 10}],
        },
    )
    model = FakeChatModel(ModelReply("", (call,)), ModelReply("vale"))

    reply = interview(model, reader, writer)

    assert (PROPOSAL_PREFIX in reply.content) is saved


@pytest.mark.parametrize(
    "text, expected",
    [
        ("me duele el hombro", ("hombro",)),
        ("evitar rodillas y muñecas", ("muneca", "rodilla")),
        ("quiero entrenar hombros", ()),
        ("no me duele el codo", ()),
    ],
)
def test_joints_to_avoid(text, expected):
    assert joints_to_avoid([ChatMessage("user", text)]) == expected


def test_joints_named_as_an_interview_answer():
    assert joints_to_avoid(INTERVIEW) == ("hombro",)
