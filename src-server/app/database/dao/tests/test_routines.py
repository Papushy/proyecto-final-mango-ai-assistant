import sqlite3

import pytest

from app.database.dao.exercises import (
    create_exercise,
    get_exercise_by_id,
    get_exercises_by_routine_id,
)
from app.database.dao.routines import (
    create_routine,
    delete_routine,
    get_routine_by_id,
    get_routine_by_name,
    get_routine_by_weekday,
    get_routines,
    update_routine,
)
from app.database.data_model.routine import Routine
from app.database.sqlite.initialize import apply_schemas


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    apply_schemas(connection)
    connection.commit()
    yield connection
    connection.close()


def test_created_routine_is_found_by_id_name_and_weekday(connection):
    created = create_routine(connection, weekday="lunes", name="Pierna")

    assert created == Routine(id=created.id, weekday="lunes", name="Pierna")
    assert get_routine_by_id(connection, created.id) == created
    assert get_routine_by_weekday(connection, "lunes") == created
    assert get_routine_by_name(connection, "Pierna") == [created]


def test_updated_name_is_returned_by_every_query(connection):
    created = create_routine(connection, weekday="lunes", name="Pierna")

    updated = update_routine(
        connection, created.id, weekday="lunes", name="Pierna y glúteo"
    )

    assert updated == Routine(id=created.id, weekday="lunes", name="Pierna y glúteo")
    assert get_routine_by_id(connection, created.id) == updated
    assert get_routine_by_weekday(connection, "lunes") == updated
    assert get_routine_by_name(connection, "Pierna y glúteo") == [updated]
    assert get_routine_by_name(connection, "Pierna") == []


def test_delete_routine_removes_its_exercises(connection):
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0
    routine = create_routine(connection, weekday="lunes", name="Pierna")
    other = create_routine(connection, weekday="martes", name="Torso")
    exercises = [
        create_exercise(
            connection,
            routine_id=routine.id,
            name=f"Ejercicio {index}",
            sets=3,
            reps=10,
            weight_kg=None,
            order=index,
        )
        for index in range(3)
    ]
    kept = create_exercise(
        connection,
        routine_id=other.id,
        name="Press",
        sets=3,
        reps=10,
        weight_kg=20.0,
        order=1,
    )

    assert delete_routine(connection, routine.id) is True

    assert get_routine_by_id(connection, routine.id) is None
    assert get_routine_by_weekday(connection, "lunes") is None
    assert get_routine_by_name(connection, "Pierna") == []
    assert get_exercises_by_routine_id(connection, routine.id) == []
    for exercise in exercises:
        assert get_exercise_by_id(connection, exercise.id) is None
    assert get_exercise_by_id(connection, kept.id) == kept
    assert get_routine_by_id(connection, other.id) == other


def test_missing_routine_queries_return_none_or_empty_list(connection):
    assert get_routine_by_id(connection, 999) is None
    assert get_routine_by_weekday(connection, "lunes") is None
    assert get_routine_by_name(connection, "Pierna") == []


def test_second_routine_on_same_weekday_fails(connection):
    first = create_routine(connection, weekday="lunes", name="Pierna")

    with pytest.raises(sqlite3.IntegrityError):
        create_routine(connection, weekday="lunes", name="Torso")

    assert get_routine_by_weekday(connection, "lunes") == first
    assert get_routine_by_name(connection, "Torso") == []


def test_create_routine_does_not_commit(connection):
    created = create_routine(connection, weekday="lunes", name="Pierna")

    connection.rollback()

    assert get_routine_by_id(connection, created.id) is None
    assert get_routine_by_weekday(connection, "lunes") is None


def test_routines_by_name_are_sorted_by_id(connection):
    tuesday = create_routine(connection, weekday="martes", name="Torso")
    thursday = create_routine(connection, weekday="jueves", name="Torso")

    assert tuesday.id < thursday.id
    assert get_routine_by_name(connection, "Torso") == [tuesday, thursday]


def test_update_or_delete_missing_routine(connection):
    existing = create_routine(connection, weekday="lunes", name="Pierna")
    orphan = create_exercise(
        connection,
        routine_id=999,
        name="Sentadilla",
        sets=4,
        reps=8,
        weight_kg=60.0,
        order=1,
    )

    assert update_routine(connection, 999, weekday="martes", name="Torso") is None
    assert delete_routine(connection, 999) is False

    assert get_routine_by_id(connection, existing.id) == existing
    assert get_routine_by_weekday(connection, "martes") is None
    assert get_exercise_by_id(connection, orphan.id) == orphan


@pytest.mark.parametrize("weekday", ["Lunes", "monday", "miércoles", ""])
def test_weekday_outside_the_week_fails(connection, weekday):
    existing = create_routine(connection, weekday="lunes", name="Pierna")

    with pytest.raises(sqlite3.IntegrityError):
        create_routine(connection, weekday=weekday, name="Torso")
    with pytest.raises(sqlite3.IntegrityError):
        update_routine(connection, existing.id, weekday=weekday, name="Torso")

    assert get_routine_by_id(connection, existing.id) == existing


def test_update_to_taken_weekday_fails(connection):
    monday = create_routine(connection, weekday="lunes", name="Pierna")
    tuesday = create_routine(connection, weekday="martes", name="Torso")

    with pytest.raises(sqlite3.IntegrityError):
        update_routine(connection, tuesday.id, weekday="lunes", name="Otro")

    assert get_routine_by_id(connection, monday.id) == monday
    assert get_routine_by_id(connection, tuesday.id) == tuesday


def test_name_query_is_exact(connection):
    created = create_routine(connection, weekday="lunes", name="Pierna")

    assert get_routine_by_name(connection, "pierna") == []
    assert get_routine_by_name(connection, "PIERNA") == []
    assert get_routine_by_name(connection, " Pierna") == []
    assert get_routine_by_name(connection, "Pierna ") == []
    assert get_routine_by_name(connection, "Pierna") == [created]


def test_missing_required_value_fails(connection):
    existing = create_routine(connection, weekday="lunes", name="Pierna")

    with pytest.raises(sqlite3.IntegrityError):
        create_routine(connection, weekday=None, name="Torso")
    with pytest.raises(sqlite3.IntegrityError):
        create_routine(connection, weekday="martes", name=None)
    with pytest.raises(sqlite3.IntegrityError):
        update_routine(connection, existing.id, weekday=None, name="Torso")
    with pytest.raises(sqlite3.IntegrityError):
        update_routine(connection, existing.id, weekday="lunes", name=None)

    assert get_routine_by_id(connection, existing.id) == existing


def dict_factory(cursor, row):
    return {column[0]: value for column, value in zip(cursor.description, row)}


@pytest.mark.parametrize("row_factory", [sqlite3.Row, dict_factory])
def test_queries_ignore_connection_row_factory(connection, row_factory):
    created = create_routine(connection, weekday="lunes", name="Pierna")
    connection.row_factory = row_factory

    assert get_routine_by_id(connection, created.id) == created
    assert get_routine_by_name(connection, "Pierna") == [created]
    assert get_routine_by_weekday(connection, "lunes") == created
    updated = update_routine(connection, created.id, weekday="lunes", name="Torso")
    assert updated == Routine(id=created.id, weekday="lunes", name="Torso")
    assert get_routine_by_id(connection, created.id) == updated
    assert connection.row_factory is row_factory


def test_get_routines(connection):
    assert get_routines(connection) == []
    first = create_routine(connection, weekday="martes", name="Torso")
    second = create_routine(connection, weekday="lunes", name="Pierna")

    assert get_routines(connection) == [first, second]
    delete_routine(connection, first.id)
    assert get_routines(connection) == [second]
