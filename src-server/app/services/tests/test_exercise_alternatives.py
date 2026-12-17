from datetime import date

import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import initialize_database
from app.domain.joint_safety import STOP_TRAINING_NOTICE, pain_again
from app.services.chat import STOP_TRAINING_PROMPT, SYSTEM_PROMPT, reply_to_chat
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ModelReply
from app.services.exercise_alternatives import (
    alternatives_context,
    find_exercise,
)
from app.services.model.pending_changes import PendingChanges

PUSH_UPS = "me duele el hombro, ¿con qué puedo cambiar las flexiones?"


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
    assert context.loaded_option.name == "Press de pecho en máquina"
    assert context.loaded_option.equipment != "peso_corporal"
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
    names = context.prompt.split(": ", 1)[1].removesuffix(". No propongas otros.")
    assert set(names.split("; ")) <= safe - {"Flexiones"}
    assert context.loaded_option is None
    assert "bajar" not in context.prompt


def test_an_unknown_exercise_adds_no_data_and_the_model_says_so(database_path):
    model = FakeChatModel(ModelReply("No sé qué ejercicio es."))

    ask(model, database_path, "cámbiame el burpee")

    assert model.calls[0][0].content == f"{SYSTEM_PROMPT} Hoy es lunes."
    assert "no sabes qué ejercicio es" in SYSTEM_PROMPT


def test_the_model_writes_the_reply_with_the_catalog_data(database_path):
    answer = (
        "No hay ejercicios de pecho que no carguen el hombro. Puedes probar "
        "Press de pecho en máquina, bajando mucho el peso y parando si duele."
    )
    model = FakeChatModel(ModelReply(answer))

    reply = ask(model, database_path, PUSH_UPS)

    system = model.calls[0][0].content
    assert "«Flexiones»" in system and "«Press de pecho en máquina»" in system
    # Nombrar el ejercicio pedido y ofrecer la opción cargada no se corrige.
    assert len(model.calls) == 1
    assert answer in reply.content


def test_repeated_pain_asks_the_model_for_the_advice(database_path):
    model = FakeChatModel(ModelReply("Consejo: Deja de entrenar y acude a un médico."))

    reply = ask(model, database_path, "me duele el hombro", "me sigue doliendo")

    assert STOP_TRAINING_PROMPT in model.calls[0][0].content
    assert reply.content.endswith("Consejo: Deja de entrenar y acude a un médico.")


def test_repeated_pain_corrects_a_proposed_exercise(database_path):
    model = FakeChatModel(
        ModelReply("Prueba Press de pecho en máquina."),
        ModelReply("Prueba Press de pecho en máquina."),
    )

    reply = ask(model, database_path, "me duele el hombro", "me sigue doliendo")

    assert len(model.calls) == 2
    assert reply.content.endswith(STOP_TRAINING_NOTICE)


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
