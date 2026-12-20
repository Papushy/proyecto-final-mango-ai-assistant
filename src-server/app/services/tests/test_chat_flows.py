import pytest

from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.services.chat.reply import reply_to_chat
from app.services.chat_flows import NO_ROUTINES, NO_ROUTINE_THAT_DAY, OPEN_FLOW
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes.confirmation import PROPOSAL_PREFIX
from app.services.routine_changes.tool_names import WRITE_TOOLS
from app.services.tests.conftest import TODAY, FakeChatModel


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


def names(tools):
    return [tool.name for tool in tools]


def test_without_intent_the_message_is_answered_as_usual(reader, writer):
    model = FakeChatModel(ModelReply("no"), ModelReply("Una respuesta normal"))

    reply = ask(model, reader, writer, ["¿qué es el RPE?"], detect_intent=True)

    assert reply == ChatMessage("assistant", "Una respuesta normal")
    assert names(model.tools[0]) == [OPEN_FLOW]
    assert set(WRITE_TOOLS) <= set(names(model.tools[1]))


def test_recommendation_opens_the_form_with_one_model_call(reader, writer):
    model = FakeChatModel(opening(intent="recommend"))

    reply = ask(model, reader, writer, ["hazme una rutina"], detect_intent=True)

    assert reply.flow == ChatFlow("recommend", "form")
    assert len(model.calls) == 1


@pytest.mark.parametrize(
    "intent, day",
    [
        ("modify", None),
        ("delete", None),
        ("delete", "viernes"),
        ("adapt", None),
        ("adapt", "viernes"),
    ],
)
def test_missing_or_empty_day_offers_days_with_routine(reader, writer, intent, day):
    save(writer, "miercoles")
    save(writer, "lunes")
    model = FakeChatModel(opening(intent=intent, day=day))

    reply = ask(model, reader, writer, ["cambia mi rutina"], detect_intent=True)

    assert reply.flow == ChatFlow(intent, "confirm", None, ("lunes", "miercoles"))


def test_modifying_a_day_without_routine_continues_as_normal_chat(reader, writer):
    save(writer, "lunes")
    model = FakeChatModel(
        opening(intent="modify", day="viernes"),
        ModelReply("¿Creo la rutina del viernes?"),
    )

    reply = ask(
        model, reader, writer, ["añade flexiones al viernes"], detect_intent=True
    )

    assert reply.flow is None
    assert reply.content.startswith("¿Creo la rutina del viernes?")
    # La clasificación y la respuesta del chat, con las funciones de escritura.
    assert len(model.calls) == 2
    assert set(WRITE_TOOLS) <= set(names(model.tools[1]))


@pytest.mark.parametrize("day", ["lunes", "hoy"])
def test_known_day_needs_no_dropdown(reader, writer, day):
    save(writer, "lunes")
    model = FakeChatModel(opening(intent="modify", day=day))

    reply = ask(model, reader, writer, ["cambia la de hoy"], detect_intent=True)

    assert reply.flow == ChatFlow("modify", "confirm", "lunes")


def test_deletion_with_known_day_asks_naming_day_and_muscles(reader, writer):
    catalog = reader.get_catalog_exercises(
        muscle_group="triceps", equipment=None, level=None, excluded_joints=()
    )
    exercises = (
        RoutineExercise(catalog[0].name.upper(), 3, 10, None),
        RoutineExercise(catalog[0].name, 3, 10, None),
        RoutineExercise("Inventado", 3, 10, None),
    )
    writer.save_routine(RoutineDetail("lunes", "Empuje", exercises), replace=False)
    model = FakeChatModel(opening(intent="delete", day="lunes"))

    reply = ask(model, reader, writer, ["borra la del lunes"], detect_intent=True)

    assert reply.content == "¿Quieres eliminar la rutina del lunes y tríceps?"
    assert reply.flow == ChatFlow("delete", "popup", "lunes")
    assert reader.get_routines() != []


def test_deletion_after_choosing_the_day_asks_without_the_model(reader, writer):
    exercise = RoutineExercise("Inventado", 3, 10, None)
    writer.save_routine(
        RoutineDetail("sabado", "Mía", (exercise,)), replace=False
    )
    model = FakeChatModel()

    reply = ask(
        model,
        reader,
        writer,
        ["borra mi rutina"],
        flow=ChatFlow("delete", "text", "sabado"),
    )

    assert reply.content == "¿Quieres eliminar la rutina «Mía» del sábado?"
    assert reply.flow == ChatFlow("delete", "popup", "sabado")
    assert model.calls == []


def test_deletion_of_a_day_without_routine_closes_the_flow(reader, writer):
    reply = ask(
        FakeChatModel(),
        reader,
        writer,
        ["borra la del lunes"],
        flow=ChatFlow("delete", "text", "lunes"),
    )

    assert reply == ChatMessage("assistant", NO_ROUTINE_THAT_DAY)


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
    assert set(WRITE_TOOLS) <= set(names(model.tools[1]))
    assert OPEN_FLOW not in names(model.tools[1])
    assert "del lunes" in model.calls[1][0].content


def test_applied_change_closes_the_flow(reader, writer):
    save(writer, "lunes")
    pending = PendingChanges()
    delete = ModelReply(
        "", (ToolCall("delete_routine", {"routine": "lunes"}),)
    )
    # La primera llamada es la que extrae los cambios de una modificación.
    model = FakeChatModel(ModelReply("no"), delete, ModelReply("Revisa el cambio"))
    flow = ChatFlow("modify", "text", "lunes")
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
