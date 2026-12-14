import sqlite3

import pytest

from app.database.dao.exercises import (
    create_exercise,
    delete_exercise,
    get_exercise_by_id,
    get_exercises_by_name,
    get_exercises_by_routine_id,
    update_exercise,
)
from app.database.dao.routines import create_routine
from app.database.data_model.exercise import Exercise
from app.database.sqlite.initialize import apply_schemas


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    apply_schemas(connection)
    connection.commit()
    yield connection
    connection.close()


@pytest.fixture
def routine(connection):
    return create_routine(connection, weekday="lunes", name="Pierna")


def add(connection, routine_id, *, name="Sentadilla", order=1, weight_kg=60.0):
    return create_exercise(
        connection,
        routine_id=routine_id,
        name=name,
        sets=4,
        reps=8,
        weight_kg=weight_kg,
        order=order,
    )


def test_created_exercise_is_returned_with_its_id(connection, routine):
    created = add(connection, routine.id)

    assert created == Exercise(
        id=created.id,
        routine_id=routine.id,
        name="Sentadilla",
        sets=4,
        reps=8,
        weight_kg=60.0,
        order=1,
    )
    assert get_exercise_by_id(connection, created.id) == created


def test_exercises_by_routine_are_sorted_by_order(connection, routine):
    third = add(connection, routine.id, name="C", order=3)
    first = add(connection, routine.id, name="A", order=1)
    second = add(connection, routine.id, name="B", order=2)

    result = get_exercises_by_routine_id(connection, routine.id)

    assert result == [first, second, third]
    assert [exercise.order for exercise in result] == [1, 2, 3]


def test_same_order_keeps_creation_order(connection, routine):
    first = add(connection, routine.id, name="A", order=1)
    second = add(connection, routine.id, name="B", order=1)
    third = add(connection, routine.id, name="C", order=1)

    assert get_exercises_by_routine_id(connection, routine.id) == [
        first,
        second,
        third,
    ]


def test_missing_exercise_queries_return_none_or_empty_list(connection, routine):
    assert get_exercise_by_id(connection, 999) is None
    assert get_exercises_by_name(connection, "Sentadilla") == []
    assert get_exercises_by_routine_id(connection, 999) == []
    assert get_exercises_by_routine_id(connection, routine.id) == []


def test_exercises_by_name_span_routines(connection, routine):
    other = create_routine(connection, weekday="martes", name="Torso")
    in_monday = add(connection, routine.id, name="Press")
    add(connection, routine.id, name="Otro", order=2)
    in_tuesday = add(connection, other.id, name="Press")

    assert get_exercises_by_name(connection, "Press") == [in_monday, in_tuesday]


def test_update_and_delete_exercise(connection, routine):
    created = add(connection, routine.id, weight_kg=60.0)

    updated = update_exercise(
        connection,
        created.id,
        routine_id=routine.id,
        name="Sentadilla",
        sets=5,
        reps=12,
        weight_kg=None,
        order=1,
    )

    assert updated == Exercise(
        id=created.id,
        routine_id=routine.id,
        name="Sentadilla",
        sets=5,
        reps=12,
        weight_kg=None,
        order=1,
    )
    assert get_exercise_by_id(connection, created.id) == updated

    assert delete_exercise(connection, created.id) is True
    assert get_exercise_by_id(connection, created.id) is None


def test_update_replaces_every_field(connection, routine):
    other = create_routine(connection, weekday="martes", name="Torso")
    created = add(connection, routine.id)

    updated = update_exercise(
        connection,
        created.id,
        routine_id=other.id,
        name="Press",
        sets=2,
        reps=15,
        weight_kg=12.5,
        order=7,
    )

    assert updated == Exercise(
        id=created.id,
        routine_id=other.id,
        name="Press",
        sets=2,
        reps=15,
        weight_kg=12.5,
        order=7,
    )
    assert get_exercises_by_routine_id(connection, routine.id) == []
    assert get_exercises_by_routine_id(connection, other.id) == [updated]


def test_update_or_delete_missing_exercise(connection, routine):
    existing = add(connection, routine.id)

    assert (
        update_exercise(
            connection,
            999,
            routine_id=routine.id,
            name="Otro",
            sets=1,
            reps=1,
            weight_kg=None,
            order=1,
        )
        is None
    )
    assert delete_exercise(connection, 999) is False

    assert get_exercises_by_routine_id(connection, routine.id) == [existing]


def test_exercise_without_weight(connection, routine):
    created = add(connection, routine.id, weight_kg=None)

    assert created.weight_kg is None
    assert get_exercise_by_id(connection, created.id).weight_kg is None
    stored = connection.execute(
        "SELECT peso_kg FROM ejercicios WHERE id = ?", (created.id,)
    ).fetchone()
    assert stored == (None,)


def test_exercise_name_query_is_exact(connection, routine):
    created = add(connection, routine.id, name="Sentadilla")

    assert get_exercises_by_name(connection, "sentadilla") == []
    assert get_exercises_by_name(connection, " Sentadilla") == []
    assert get_exercises_by_name(connection, "Sentadilla ") == []
    assert get_exercises_by_name(connection, "Sentadilla") == [created]


@pytest.mark.parametrize("field", ["name", "sets", "reps", "order"])
def test_missing_required_value_fails(connection, routine, field):
    values = {"name": "Sentadilla", "sets": 4, "reps": 8, "order": 1}
    existing = add(connection, routine.id)
    values[field] = None

    with pytest.raises(sqlite3.IntegrityError):
        create_exercise(connection, routine_id=routine.id, weight_kg=None, **values)
    with pytest.raises(sqlite3.IntegrityError):
        update_exercise(
            connection, existing.id, routine_id=routine.id, weight_kg=None, **values
        )

    assert get_exercises_by_routine_id(connection, routine.id) == [existing]


def test_missing_routine_id_fails(connection, routine):
    existing = add(connection, routine.id)

    with pytest.raises(sqlite3.IntegrityError):
        create_exercise(
            connection,
            routine_id=None,
            name="X",
            sets=1,
            reps=1,
            weight_kg=None,
            order=1,
        )

    assert get_exercises_by_routine_id(connection, routine.id) == [existing]


def dict_factory(cursor, row):
    return {column[0]: value for column, value in zip(cursor.description, row)}


@pytest.mark.parametrize("row_factory", [sqlite3.Row, dict_factory])
def test_queries_ignore_connection_row_factory(connection, routine, row_factory):
    created = add(connection, routine.id)
    connection.row_factory = row_factory

    assert get_exercise_by_id(connection, created.id) == created
    assert get_exercises_by_name(connection, "Sentadilla") == [created]
    assert get_exercises_by_routine_id(connection, routine.id) == [created]
    updated = update_exercise(
        connection,
        created.id,
        routine_id=routine.id,
        name="Prensa",
        sets=3,
        reps=12,
        weight_kg=None,
        order=2,
    )
    assert updated == Exercise(
        id=created.id,
        routine_id=routine.id,
        name="Prensa",
        sets=3,
        reps=12,
        weight_kg=None,
        order=2,
    )
    assert get_exercise_by_id(connection, created.id) == updated
    assert connection.row_factory is row_factory
