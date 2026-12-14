import sqlite3

import pytest

from app.database.dao.exercise_catalog import (
    EQUIPMENT,
    JOINTS,
    LEVELS,
    MUSCLE_GROUPS,
    get_catalog_exercises,
)
from app.database.data_model.catalog_exercise import CatalogExercise
from app.database.sqlite.initialize import initialize_database


@pytest.fixture
def catalog_connection(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    connection = sqlite3.connect(path)
    yield connection
    connection.close()


def test_catalog_content_is_complete(catalog_connection):
    exercises = get_catalog_exercises(catalog_connection)
    assert 60 <= len(exercises) <= 80
    names = [exercise.name for exercise in exercises]
    assert len(names) == len(set(names))
    for exercise in exercises:
        assert exercise.instructions.strip()
        assert exercise.joints
        assert exercise.primary_muscle_group not in exercise.secondary_muscle_groups
    primaries = {exercise.primary_muscle_group for exercise in exercises}
    assert primaries == set(MUSCLE_GROUPS)
    assert {exercise.equipment for exercise in exercises} == set(EQUIPMENT)
    assert {exercise.level for exercise in exercises} == set(LEVELS)


def test_filters_by_muscle_group_equipment_and_level(catalog_connection):
    filtered = get_catalog_exercises(
        catalog_connection,
        muscle_group="pecho",
        equipment="peso_corporal",
        level="principiante",
    )
    assert filtered
    for exercise in filtered:
        assert exercise.primary_muscle_group == "pecho"
        assert exercise.equipment == "peso_corporal"
        assert exercise.level == "principiante"
    all_matching = {
        exercise.id
        for exercise in get_catalog_exercises(catalog_connection)
        if exercise.primary_muscle_group == "pecho"
        and exercise.equipment == "peso_corporal"
        and exercise.level == "principiante"
    }
    assert {exercise.id for exercise in filtered} == all_matching


def test_excludes_exercises_that_load_a_joint(catalog_connection):
    without_shoulder = get_catalog_exercises(
        catalog_connection, excluded_joints=["hombro"]
    )
    for exercise in without_shoulder:
        assert "hombro" not in exercise.joints
    without_knee_ankle = get_catalog_exercises(
        catalog_connection, excluded_joints=["rodilla", "tobillo"]
    )
    for exercise in without_knee_ankle:
        assert "rodilla" not in exercise.joints
        assert "tobillo" not in exercise.joints
    all_ids = {exercise.id for exercise in get_catalog_exercises(catalog_connection)}
    knee_ankle_ids = {
        exercise.id
        for exercise in get_catalog_exercises(catalog_connection)
        if "rodilla" in exercise.joints or "tobillo" in exercise.joints
    }
    assert {exercise.id for exercise in without_knee_ankle} == all_ids - knee_ankle_ids


def test_without_filters_returns_whole_catalog(catalog_connection):
    exercises = get_catalog_exercises(catalog_connection)
    count = catalog_connection.execute(
        "SELECT COUNT(*) FROM catalogo_ejercicios"
    ).fetchone()[0]
    assert len(exercises) == count
    for exercise in exercises:
        assert isinstance(exercise, CatalogExercise)
        assert exercise.name
        assert exercise.primary_muscle_group in MUSCLE_GROUPS


@pytest.mark.parametrize(
    "kwargs, unknown",
    [
        ({"muscle_group": "piernas"}, "piernas"),
        ({"equipment": "trx"}, "trx"),
        ({"level": "experto"}, "experto"),
        ({"excluded_joints": ["codo", "tobo"]}, "tobo"),
    ],
    ids=["muscle_group", "equipment", "level", "excluded_joints"],
)
def test_unknown_value_raises_without_echoing_it(catalog_connection, kwargs, unknown):
    with pytest.raises(ValueError) as raised:
        get_catalog_exercises(catalog_connection, **kwargs)
    message = str(raised.value)
    assert unknown not in message


def test_excluded_joints_as_string_is_rejected(catalog_connection):
    with pytest.raises(ValueError, match="colección"):
        get_catalog_exercises(catalog_connection, excluded_joints="hombro")


def test_no_match_returns_empty_list(catalog_connection):
    exercises = get_catalog_exercises(
        catalog_connection,
        muscle_group="pecho",
        equipment="kettlebell",
        level="avanzado",
    )
    assert exercises == []


def test_query_does_not_write(catalog_connection):
    changes_before = catalog_connection.total_changes
    get_catalog_exercises(catalog_connection, excluded_joints=["hombro"])
    assert catalog_connection.total_changes == changes_before
    assert catalog_connection.in_transaction is False