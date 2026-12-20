from datetime import date

import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.domain.joint_safety import STOP_TRAINING_NOTICE, pain_again
from app.services.chat.prompts import SWAP_FALLBACK, SYSTEM_PROMPT
from app.services.chat.instructions import asks_for_swap
from app.services.chat.reply import reply_to_chat
from app.services.chat_flows import OPEN_FLOW
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.exercise_alternatives import (
    alternatives_context,
    find_exercise,
    follow_up_context,
    safe_suggestions,
)
from app.services.exercise_alternatives import NO_DECIDING
from app.services.model.pending_changes import PendingChanges
from app.services.tests.conftest import FakeChatModel

PUSH_UPS = "me duele el hombro, ¿con qué puedo cambiar las flexiones?"


@pytest.fixture
def catalog(reader):
    return reader.get_catalog_exercises(
        muscle_group=None, equipment=None, level=None, excluded_joints=()
    )


def ask(model, database_path, *said):
    history = []
    for text in said:
        history += [ChatMessage("user", text), ChatMessage("assistant", "vale")]
    return reply_to_chat(
        model,
        SqliteTrainingReader(database_path),
        SqliteTrainingWriter(database_path),
        history[:-1],
        date(2026, 12, 14),
        PendingChanges(),
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("no puedo hacer flexiones", "Flexiones"),
        ("¿con qué cambio la flexión?", "Flexiones"),
        ("qué hago en vez de sentadillas", "Sentadilla"),
        ("me molesta el remo", "Remo"),
    ],
)
def test_finds_the_exercise_by_its_name_or_a_short_one(catalog, text, expected):
    found = find_exercise(catalog, text)

    assert found is not None and found.name.startswith(expected)


@pytest.mark.parametrize(
    "text",
    [
        "con qué cambio el curl",  # bíceps, antebrazos e isquiotibiales
        "quiero bajar el peso",
        "cámbiame el burpee",
        "hazme una rutina",
    ],
)
def test_an_ambiguous_or_unknown_name_is_not_recognized(catalog, text):
    assert find_exercise(catalog, text) is None


def test_without_a_safe_option_offers_one_loaded_exercise_and_the_advice(reader):
    context = alternatives_context(reader, PUSH_UPS, ("hombro",))

    assert context.exercise.name == "Flexiones"
    assert "no hay ningún otro ejercicio de pecho sin cargar hombro" in (
        context.prompt
    )
    assert [e.name for e in context.options] == ["Press de pecho en máquina"]
    assert "bajar considerablemente el peso" in context.prompt
    assert "parar si nota dolor" in context.prompt


def test_safe_options_come_from_the_same_muscle(reader):
    context = alternatives_context(
        reader, "dame una alternativa a las flexiones", ("rodilla",)
    )

    safe = {
        e.name
        for e in reader.get_catalog_exercises(
            muscle_group="pecho",
            equipment=None,
            level=None,
            excluded_joints=("rodilla",),
        )
    }
    names = (
        context.prompt.split(": ", 1)[1]
        .removesuffix(NO_DECIDING)
        .removesuffix(". No propongas otros.")
    )
    assert set(names.split("; ")) <= safe - {"Flexiones"}
    assert {e.primary_muscle_group for e in context.options} == {"pecho"}
    assert "bajar" not in context.prompt


def test_an_unknown_exercise_adds_no_data_and_the_model_says_so(database_path):
    model = FakeChatModel(ModelReply("No sé qué ejercicio es."))

    ask(model, database_path, "cámbiame el burpee")

    assert model.calls[0][0].content == f"{SYSTEM_PROMPT} Hoy es lunes."
    assert "no sabes qué ejercicio es" in SYSTEM_PROMPT


def test_the_reply_with_a_loaded_option_comes_from_the_server(database_path):
    answer = (
        "Una alternativa segura que no sobrecarga el hombro es Press de "
        "pecho en máquina."
    )
    model = FakeChatModel(ModelReply(answer))

    reply = ask(model, database_path, PUSH_UPS)

    system = model.calls[0][0].content
    assert "«Flexiones»" in system and "«Press de pecho en máquina»" in system
    # El modelo no describe la opción: carga el hombro y el texto es el fijo.
    assert len(model.calls) == 1
    assert answer not in reply.content
    assert SWAP_FALLBACK in reply.content
    assert "Press de pecho en máquina" in reply.content


@pytest.mark.parametrize(
    "answer",
    [
        "No puedo recomendarte un sustituto sin saber más sobre la lesión.",
        "Deja las flexiones y consulta a un profesional.",
    ],
)
def test_if_the_model_offers_no_option_the_server_does(database_path, answer):
    model = FakeChatModel(ModelReply(answer))

    reply = ask(model, database_path, PUSH_UPS)

    # Sin segunda llamada: responde el servidor con la opción válida.
    assert len(model.calls) == 1
    assert SWAP_FALLBACK in reply.content
    assert "Press de pecho en máquina" in reply.content


def test_a_swap_only_shows_the_model_the_same_muscle(database_path):
    model = FakeChatModel(
        ModelReply("Extensión de tríceps en polea."),
        ModelReply("Extensión de tríceps en polea."),
    )

    reply = ask(model, database_path, PUSH_UPS)

    system = model.calls[0][0].content
    assert "Press de pecho en máquina" in system
    assert "Extensión de tríceps" not in system
    assert SWAP_FALLBACK in reply.content
    assert "Press de pecho en máquina" in reply.content
    assert "Extensión de tríceps" not in reply.content


def test_repeated_pain_answers_only_the_advice(database_path):
    model = FakeChatModel()

    reply = ask(model, database_path, PUSH_UPS, PUSH_UPS)

    assert reply.content == STOP_TRAINING_NOTICE
    assert model.calls == []


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        (["me duele el hombro", "me sigue doliendo"], True),
        (["me duele el hombro", "todavía me duele al empujar"], True),
        (["me duele el hombro"], False),
        (["me duele el hombro", "ya no me duele"], False),
        (["hazme una rutina", "me duele el codo"], False),
    ],
)
def test_pain_mentioned_again(said, expected):
    assert pain_again([ChatMessage("user", text) for text in said]) is expected


def test_a_swap_request_never_opens_a_flow(database_path):
    model = FakeChatModel(ModelReply("Press de pecho en máquina."))

    reply = reply_to_chat(
        model,
        SqliteTrainingReader(database_path),
        SqliteTrainingWriter(database_path),
        [ChatMessage("user", "no quiero hacer flexiones, recomiéndame un ejercicio")],
        date(2026, 12, 14),
        PendingChanges(),
        detect_intent=True,
    )

    assert len(model.calls) == 1
    assert reply.flow is None


def test_asking_for_another_one_remembers_the_exercise_named_before(reader):
    messages = [
        ChatMessage("user", PUSH_UPS),
        ChatMessage("assistant", "Solo hay una opción."),
        ChatMessage("user", "da igual recomiéndame otro"),
    ]

    context = follow_up_context(reader, messages, ("hombro",))

    assert context is not None
    assert context.exercise.name == "Flexiones"


@pytest.mark.parametrize("text", ["hola", "qué tal estás"])
def test_a_message_without_follow_up_words_keeps_no_earlier_exercise(reader, text):
    messages = [
        ChatMessage("user", PUSH_UPS),
        ChatMessage("assistant", "Solo hay una opción."),
        ChatMessage("user", text),
    ]

    assert follow_up_context(reader, messages, ("hombro",)) is None


def test_the_loaded_option_is_not_called_safe(reader):
    context = alternatives_context(reader, PUSH_UPS, ("hombro",))

    assert "SÍ carga hombro" in context.prompt
    assert "no lo llames seguro" in context.prompt


def test_asking_for_another_one_does_not_open_a_routine_form(database_path):
    model = FakeChatModel(ModelReply("Prueba el press de pecho en máquina."))
    reader = SqliteTrainingReader(database_path)
    messages = [
        ChatMessage("user", PUSH_UPS),
        ChatMessage("assistant", "Solo hay una opción."),
        ChatMessage("user", "da igual recomiéndame otro"),
    ]

    reply = reply_to_chat(
        model,
        reader,
        SqliteTrainingWriter(database_path),
        messages,
        date(2026, 12, 14),
        PendingChanges(),
        detect_intent=True,
    )

    assert reply.flow is None
    # Sin clasificación: solo la respuesta del chat, con el ejercicio recordado.
    assert len(model.calls) == 1
    assert "Flexiones" in model.calls[0][0].content


@pytest.mark.parametrize(
    "text",
    [
        "me duele el hombro cambia las flexiones de hoy por otro ejercicio",
        "sustituye las flexiones, me duele el hombro",
        "cambia las flexiones por otras, me duele el hombro",
    ],
)
def test_replacing_an_exercise_is_a_swap_and_opens_no_flow(database_path, text):
    # Si se clasificara la intención, el modelo abriría el flujo de adaptar.
    opening = ModelReply(
        "", (ToolCall(OPEN_FLOW, {"intent": "adapt", "day": "hoy"}),)
    )
    model = FakeChatModel(opening, ModelReply("No puedo recomendar nada."))

    reply = reply_to_chat(
        model,
        SqliteTrainingReader(database_path),
        SqliteTrainingWriter(database_path),
        [ChatMessage("user", text)],
        date(2026, 12, 14),
        PendingChanges(),
        detect_intent=True,
    )

    assert reply.flow is None
    # Sin clasificación: la primera llamada ya lleva las instrucciones del chat.
    assert model.calls[0][0].content.startswith(SYSTEM_PROMPT)
    assert "Press de pecho en máquina" in reply.content


def test_changing_a_routine_is_not_a_swap(reader):
    context = alternatives_context(reader, "cambia mi rutina por otra", ())

    assert not asks_for_swap(context, "cambia mi rutina por otra")


@pytest.mark.parametrize(
    "text",
    [
        "me duele el hombro, recomiéndame un ejercicio",
        "me duele el hombro quiero otro ejercicio",
        "tengo el hombro lesionado dime un ejercicio que pueda hacer",
    ],
)
def test_a_loose_exercise_with_a_joint_to_avoid_is_answered_by_the_server(
    database_path, text
):
    model = FakeChatModel()

    reply = ask(model, database_path, text)

    assert model.calls == []
    assert "no cargan hombro" in reply.content
    assert reply.flow is None


def test_the_muscle_of_the_exercise_being_changed_filters_the_suggestions(reader):
    messages = [
        ChatMessage("user", "no puedo hacer flexiones por el hombro"),
        ChatMessage("user", "recomiéndame un ejercicio"),
    ]

    text = safe_suggestions(reader, messages, ("hombro",))

    assert text is not None
    assert text.count("\n- ") == 1
    assert "- pecho:" in text
    assert "Flexiones" not in text


def test_a_named_muscle_limits_the_suggestions(reader):
    messages = [ChatMessage("user", "me duele el hombro dame un ejercicio de abdomen")]

    text = safe_suggestions(reader, messages, ("hombro",))

    assert text is not None
    assert text.count("\n- ") == 1
    assert "- abdomen:" in text


@pytest.mark.parametrize(
    "text",
    [
        "me duele el hombro",
        "me duele el hombro, hazme una rutina con ejercicios",
        "recomiéndame un ejercicio",
    ],
)
def test_other_messages_get_no_server_suggestions(reader, text):
    joints = () if text == "recomiéndame un ejercicio" else ("hombro",)

    assert safe_suggestions(reader, [ChatMessage("user", text)], joints) is None
