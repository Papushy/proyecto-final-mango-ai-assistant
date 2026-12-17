import pytest

from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.sqlite.initialize import initialize_database
from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.routine_recommendation.proposal import PROPOSE_ROUTINE
from app.services.routine_recommendation.recommend import recommend_routine
from app.services.routine_recommendation.texts import NO_EXERCISES


class FakeChatModel:
    def __init__(self, *exercises):
        self.exercises = list(exercises)
        self.prompts = []

    def chat(self, messages, tools=()):
        self.prompts.append(messages[0].content)
        call = ToolCall(PROPOSE_ROUTINE, {"exercises": self.exercises})
        return ModelReply("", (call,))


@pytest.fixture
def reader(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return SqliteTrainingReader(path)


@pytest.fixture
def catalog(reader):
    exercises = reader.get_catalog_exercises(
        muscle_group=None, equipment=None, level=None, excluded_joints=()
    )
    return {exercise.name: exercise for exercise in exercises}


def criteria(**changes):
    values = {
        "day": "lunes",
        "objective": "hipertrofia",
        "equipment": ("mancuernas",),
        "level": "intermedio",
        "muscle_groups": ("pecho", "espalda"),
    }
    return RecommendationCriteria(**{**values, **changes})


def names(result):
    return [exercise.name for exercise in result.routine.exercises]


def test_keeps_only_admitted_exercises_and_covers_every_group(reader, catalog):
    model = FakeChatModel(
        {"name": "press de banca con mancuernas", "sets": 4, "reps": 8},
        {"name": "Press de banca con barra", "sets": 3, "reps": 10},
        {"name": "Ejercicio inventado", "sets": 3, "reps": 10},
    )

    result = recommend_routine(
        model, reader, [], criteria(include_loads=True)
    )

    first = result.routine.exercises[0]
    assert (first.name, first.sets, first.reps) == (
        "Press de banca con mancuernas",
        4,
        8,
    )
    chosen = [catalog[name] for name in names(result)]
    assert {e.primary_muscle_group for e in chosen} == {"pecho", "espalda"}
    assert {e.equipment for e in chosen} <= {"mancuernas", "peso_corporal"}
    assert "avanzado" not in {e.level for e in chosen}


def test_injuries_exclude_muscle_and_joint_without_reaching_the_model(
    reader, catalog
):
    model = FakeChatModel()

    result = recommend_routine(
        model,
        reader,
        [],
        criteria(
            muscle_groups=("pecho", "espalda", "cuadriceps"),
            injured_muscles=("pecho",),
            injured_joints=("rodilla",),
        ),
    )

    for name in names(result):
        assert catalog[name].primary_muscle_group != "pecho"
        assert "rodilla" not in catalog[name].joints
    assert result.content.startswith(PROFESSIONAL_NOTICE)
    assert "rodilla" not in model.prompts[0].lower()
    assert "rodilla" not in result.routine.name


def test_joints_mentioned_in_the_chat_are_excluded(reader, catalog):
    history = [ChatMessage("user", "me duele el hombro, hazme una rutina")]

    result = recommend_routine(
        FakeChatModel(),
        reader,
        history,
        criteria(muscle_groups=("abdomen", "biceps")),
    )

    assert all("hombro" not in catalog[name].joints for name in names(result))


def test_another_recommendation_is_different(reader):
    first = recommend_routine(FakeChatModel(), reader, [], criteria())

    second = recommend_routine(
        FakeChatModel(), reader, [], criteria(previous=tuple(names(first)))
    )

    assert set(names(second)) != set(names(first))


def test_without_admitted_exercises_there_is_no_routine(reader):
    model = FakeChatModel()

    result = recommend_routine(
        model,
        reader,
        [],
        criteria(muscle_groups=("pecho",), injured_muscles=("pecho",)),
    )

    assert result.routine is None
    assert NO_EXERCISES in result.content
    assert model.prompts == []


@pytest.mark.parametrize(
    "changes, text, filled",
    [
        ({}, "recomiéndame una rutina", False),
        ({"beginner": True}, "recomiéndame una rutina", True),
        ({}, "dame una rutina con series, repeticiones y peso", True),
    ],
)
def test_loads_only_for_beginners_or_on_request(reader, changes, text, filled):
    messages = [ChatMessage("user", text)]

    result = recommend_routine(
        FakeChatModel(), reader, messages, criteria(**changes)
    )

    exercises = result.routine.exercises
    assert all((e.sets is not None) == filled for e in exercises)
    assert any(e.weight_kg is not None for e in exercises) == filled
    assert ("orientativos" in result.content) == filled


def test_beginner_setting_decides_the_weights(reader):
    def weights(**changes):
        result = recommend_routine(
            FakeChatModel(),
            reader,
            [],
            criteria(include_loads=True, **changes),
        )
        return {e.name: e.weight_kg for e in result.routine.exercises}

    by_setting = weights(beginner=True, level="intermedio")
    regular = weights(level="intermedio")

    assert all(
        by_setting[name] < regular[name]
        for name in by_setting.keys() & regular.keys()
        if regular[name] is not None
    )
    assert by_setting.keys() & regular.keys()
