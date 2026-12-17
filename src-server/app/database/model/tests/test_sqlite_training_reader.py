import sqlite3

import pytest

from app.database.dao import exercise_catalog
from app.database.dao.exercises import create_exercise
from app.database.dao.routines import create_routine
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.sqlite.initialize import initialize_database
from app.database.model import sqlite_training_reader
from app.services.routine_changes import arguments
from app.domain.data_model.training import WEEKDAYS
from app.domain.data_model import training
from app.domain.data_model.training import (
    CatalogFilters,
    RoutineDetail,
    RoutineExercise,
)


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return path


@pytest.fixture
def reader(database_path):
    return SqliteTrainingReader(database_path)


def write(database_path, operation):
    connection = sqlite3.connect(database_path)
    try:
        operation(connection)
        connection.commit()
    finally:
        connection.close()


def query(reader, **filters):
    arguments = {
        "muscle_group": None,
        "equipment": None,
        "level": None,
        "excluded_joints": (),
        **filters,
    }
    return reader.get_catalog_exercises(**arguments)


def test_routine_for_weekday_with_exercises_in_order(database_path, reader):
    def add(connection):
        routine = create_routine(connection, weekday="lunes", name="Empuje")
        for name, weight, order in (("Fondos", None, 2), ("Press", 60.0, 1)):
            create_exercise(
                connection,
                routine_id=routine.id,
                name=name,
                sets=4,
                reps=8,
                weight_kg=weight,
                order=order,
            )

    write(database_path, add)

    assert reader.get_routine_for_weekday("lunes") == RoutineDetail(
        "lunes",
        "Empuje",
        (
            RoutineExercise("Press", 4, 8, 60.0),
            RoutineExercise("Fondos", 4, 8, None),
        ),
    )
    assert reader.get_routine_for_weekday("martes") is None


def test_get_routines_in_weekday_order(database_path, reader):
    def add(connection):
        # Se insertan desordenadas: el orden sale del día de la semana.
        for weekday in ("viernes", "lunes", "domingo", "miercoles"):
            routine = create_routine(connection, weekday=weekday, name=weekday.title())
            for name, order in (("Segundo", 2), ("Primero", 1)):
                create_exercise(
                    connection,
                    routine_id=routine.id,
                    name=name,
                    sets=3,
                    reps=10,
                    weight_kg=None,
                    order=order,
                )

    assert reader.get_routines() == []
    write(database_path, add)

    result = reader.get_routines()

    assert [r.weekday for r in result] == ["lunes", "miercoles", "viernes", "domingo"]
    for routine in result:
        assert routine.exercises == (
            RoutineExercise("Primero", 3, 10, None),
            RoutineExercise("Segundo", 3, 10, None),
        )
    assert result[0] == reader.get_routine_for_weekday("lunes")


def test_get_routines_includes_routines_without_exercises(database_path, reader):
    write(database_path, lambda c: create_routine(c, weekday="martes", name="Vacia"))

    assert reader.get_routines() == [RoutineDetail("martes", "Vacia", ())]


def test_catalog_filters_by_group_and_equipment(reader):
    everything = {exercise.name for exercise in query(reader)}

    result = query(reader, muscle_group="pecho", equipment="mancuernas")

    assert result
    for exercise in result:
        assert exercise.name in everything
        assert exercise.primary_muscle_group == "pecho"
        assert exercise.equipment == "mancuernas"
        # Sin identificadores ni instrucciones.
        assert set(vars(exercise)) == {
            "name",
            "primary_muscle_group",
            "equipment",
            "level",
            "joints",
            "secondary_muscle_groups",
        }


def test_catalog_filters_by_level(reader):
    result = query(reader, level="principiante")

    assert result
    assert {exercise.level for exercise in result} == {"principiante"}


def test_catalog_excludes_joint(reader):
    legs = query(reader, muscle_group="cuadriceps")
    assert any("rodilla" in exercise.joints for exercise in legs)

    for group in ("cuadriceps", "isquiotibiales", "gluteos", "gemelos", None):
        result = query(
            reader, muscle_group=group, excluded_joints=("rodilla",)
        )
        assert all("rodilla" not in exercise.joints for exercise in result)
    assert query(reader, excluded_joints=("rodilla",))


@pytest.mark.parametrize(
    "filters",
    [
        {"muscle_group": "valor-secreto"},
        {"excluded_joints": ("valor-secreto",)},
    ],
    ids=["grupo", "articulacion"],
)
def test_unknown_value_raises_without_value(reader, filters):
    with pytest.raises(ValueError) as raised:
        query(reader, **filters)

    assert "valor-secreto" not in str(raised.value)


def test_catalog_filters_are_the_dao_vocabulary(tmp_path):
    database_path = tmp_path / "mango.db"

    filters = SqliteTrainingReader(database_path).get_catalog_filters()

    assert filters == CatalogFilters(
        exercise_catalog.MUSCLE_GROUPS,
        exercise_catalog.EQUIPMENT,
        exercise_catalog.LEVELS,
        exercise_catalog.JOINTS,
    )
    assert not database_path.exists()


@pytest.mark.parametrize(
    "read",
    [lambda r: r.get_routine_for_weekday("lunes"), lambda r: r.get_routines(), query],
    ids=["rutina", "rutinas", "catalogo"],
)
def test_missing_database_is_not_created(tmp_path, read):
    database_path = tmp_path / "mango.db"

    with pytest.raises(sqlite3.OperationalError):
        read(SqliteTrainingReader(database_path))

    assert list(tmp_path.iterdir()) == []


def test_each_query_opens_read_only_and_closes(reader, monkeypatch):
    real_connect = sqlite3.connect
    opened = []

    def spy(*args, **kwargs):
        connection = real_connect(*args, **kwargs)
        opened.append(connection)
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM catalogo_ejercicios")
        return connection

    monkeypatch.setattr(sqlite3, "connect", spy)

    reader.get_routine_for_weekday("lunes")
    reader.get_routines()
    query(reader)

    assert len(opened) == 3
    for connection in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")


def test_weekdays_match_routines_schema(database_path, reader):
    def add(connection):
        for weekday in WEEKDAYS:
            create_routine(connection, weekday=weekday, name=weekday)

    write(database_path, add)

    for weekday in WEEKDAYS:
        assert reader.get_routine_for_weekday(weekday).weekday == weekday


def test_weekdays_have_one_source():
    assert arguments.WEEKDAYS is training.WEEKDAYS
    assert sqlite_training_reader.WEEKDAYS is training.WEEKDAYS
    assert WEEKDAYS is training.WEEKDAYS
    assert not hasattr(sqlite_training_reader, "_WEEKDAY_ORDER")
