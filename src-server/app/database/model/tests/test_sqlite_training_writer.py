import sqlite3
from pathlib import Path

import pytest

from app.database.dao.exercises import create_exercise
from app.database.dao.routines import create_routine
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import initialize_database
from app.services.data_model.training import RoutineDetail, RoutineExercise
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)

PRESS = RoutineExercise("Press banca", 4, 8, 60.0)
FONDOS = RoutineExercise("Fondos", 3, 10, None)
REMO = RoutineExercise("Remo", 4, 8, 50.0)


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
    return SqliteTrainingWriter(database_path)


def snapshot(database_path):
    connection = sqlite3.connect(database_path)
    try:
        return (
            connection.execute("SELECT * FROM rutinas ORDER BY id").fetchall(),
            connection.execute("SELECT * FROM ejercicios ORDER BY id").fetchall(),
        )
    finally:
        connection.close()


def monday(*exercises):
    return RoutineDetail("lunes", "Empuje", tuple(exercises))


def test_save_routine_stores_exercises_in_order(writer, reader):
    writer.save_routine(monday(PRESS, FONDOS), replace=False)

    assert reader.get_routine_for_weekday("lunes") == monday(PRESS, FONDOS)


def test_save_routine_without_exercises(writer, reader):
    writer.save_routine(monday(), replace=False)

    assert reader.get_routine_for_weekday("lunes") == monday()


def test_save_routine_replace(writer, reader, database_path):
    writer.save_routine(RoutineDetail("martes", "Vieja", (REMO, PRESS)), replace=False)
    writer.save_routine(RoutineDetail("martes", "Nueva", (FONDOS,)), replace=True)

    assert reader.get_routine_for_weekday("martes") == RoutineDetail(
        "martes", "Nueva", (FONDOS,)
    )
    # Sin copias de la rutina eliminada.
    rutinas, ejercicios = snapshot(database_path)
    assert len(rutinas) == 1
    assert [row[2] for row in ejercicios] == ["Fondos"]


def test_save_routine_replace_on_a_free_day_just_saves(writer, reader):
    writer.save_routine(monday(PRESS), replace=True)

    assert reader.get_routine_for_weekday("lunes") == monday(PRESS)


def test_taken_day_raises_routine_day_taken_error(writer, reader, database_path):
    writer.save_routine(monday(PRESS), replace=False)
    before = snapshot(database_path)

    with pytest.raises(RoutineDayTakenError) as raised:
        writer.save_routine(RoutineDetail("lunes", "Otra", (FONDOS,)), replace=False)

    assert raised.value.weekday == "lunes"
    assert isinstance(raised.value.__cause__, sqlite3.IntegrityError)
    assert snapshot(database_path) == before


def test_edit_routine_to_a_taken_day_raises_and_changes_nothing(
    writer, database_path
):
    writer.save_routine(monday(PRESS), replace=False)
    writer.save_routine(RoutineDetail("martes", "Espalda", (REMO,)), replace=False)
    before = snapshot(database_path)

    with pytest.raises(RoutineDayTakenError) as raised:
        writer.edit_routine("lunes", name="Otro", new_weekday="martes")

    assert raised.value.weekday == "martes"
    assert isinstance(raised.value.__cause__, sqlite3.IntegrityError)
    assert snapshot(database_path) == before


def test_failed_change_leaves_database_unchanged(writer, reader, database_path):
    writer.save_routine(monday(PRESS), replace=False)
    before = snapshot(database_path)
    # El segundo ejercicio (sin nombre) la base lo rechaza: la rutina y el primero se deshacen.
    broken = RoutineDetail(
        "martes", "Rota", (FONDOS, RoutineExercise(None, 1, 1, None))
    )

    with pytest.raises(sqlite3.IntegrityError):
        writer.save_routine(broken, replace=False)

    assert snapshot(database_path) == before
    assert reader.get_routine_for_weekday("martes") is None


def test_failed_replace_keeps_the_replaced_routine(writer, reader, database_path):
    writer.save_routine(monday(PRESS), replace=False)
    before = snapshot(database_path)
    broken = RoutineDetail("lunes", "Rota", (RoutineExercise(None, 1, 1, None),))

    with pytest.raises(sqlite3.IntegrityError):
        writer.save_routine(broken, replace=True)

    assert snapshot(database_path) == before
    assert reader.get_routine_for_weekday("lunes") == monday(PRESS)


def test_missing_database_is_not_created(tmp_path):
    database_path = tmp_path / "mango.db"
    writer = SqliteTrainingWriter(database_path)

    with pytest.raises(sqlite3.OperationalError):
        writer.save_routine(monday(PRESS), replace=False)

    assert list(tmp_path.iterdir()) == []


def test_each_operation_changes_database(writer, reader):
    writer.save_routine(monday(PRESS, FONDOS), replace=False)

    writer.save_exercise("lunes", REMO)
    assert reader.get_routine_for_weekday("lunes") == monday(PRESS, FONDOS, REMO)

    edited = RoutineExercise("Fondos lastrados", 5, 6, 10.0)
    writer.edit_exercise("lunes", 2, edited)
    assert reader.get_routine_for_weekday("lunes") == monday(PRESS, edited, REMO)

    writer.delete_exercise("lunes", 1)
    assert reader.get_routine_for_weekday("lunes") == monday(edited, REMO)

    writer.edit_routine("lunes", name="Torso", new_weekday="miercoles")
    assert reader.get_routine_for_weekday("lunes") is None
    assert reader.get_routine_for_weekday("miercoles") == RoutineDetail(
        "miercoles", "Torso", (edited, REMO)
    )

    writer.delete_routine("miercoles")
    assert reader.get_routine_for_weekday("miercoles") is None
    assert reader.get_routines() == []


def test_delete_routine_removes_its_exercises_and_only_its_own(
    writer, reader, database_path
):
    writer.save_routine(monday(PRESS, FONDOS), replace=False)
    writer.save_routine(RoutineDetail("martes", "Espalda", (REMO,)), replace=False)

    writer.delete_routine("lunes")

    _, ejercicios = snapshot(database_path)
    assert [row[2] for row in ejercicios] == ["Remo"]
    assert reader.get_routine_for_weekday("martes") is not None


def test_save_exercise_goes_after_the_highest_order(writer, database_path, reader):
    connection = sqlite3.connect(database_path)
    try:
        routine = create_routine(connection, weekday="lunes", name="Empuje")
        for name, order in (("A", 5), ("B", 2)):
            create_exercise(
                connection,
                routine_id=routine.id,
                name=name,
                sets=1,
                reps=1,
                weight_kg=None,
                order=order,
            )
        connection.commit()
    finally:
        connection.close()

    writer.save_exercise("lunes", FONDOS)

    names = [e.name for e in reader.get_routine_for_weekday("lunes").exercises]
    assert names == ["B", "A", "Fondos"]


def test_edit_exercise_keeps_its_position(writer, reader):
    writer.save_routine(monday(PRESS, FONDOS, REMO), replace=False)

    writer.edit_exercise("lunes", 1, RoutineExercise("Press inclinado", 3, 12, None))

    names = [e.name for e in reader.get_routine_for_weekday("lunes").exercises]
    assert names == ["Press inclinado", "Fondos", "Remo"]


@pytest.mark.parametrize(
    "operation",
    [
        lambda w: w.edit_routine("jueves", name="x", new_weekday="viernes"),
        lambda w: w.delete_routine("jueves"),
        lambda w: w.save_exercise("jueves", FONDOS),
        lambda w: w.edit_exercise("jueves", 1, FONDOS),
        lambda w: w.delete_exercise("jueves", 1),
    ],
    ids=["editar", "eliminar", "guardar_ejercicio", "editar_ejercicio", "eliminar_ejercicio"],
)
def test_missing_routine_raises_routine_not_found_error(
    writer, database_path, operation
):
    before = snapshot(database_path)

    with pytest.raises(RoutineNotFoundError) as raised:
        operation(writer)

    assert raised.value.weekday == "jueves"
    assert snapshot(database_path) == before


@pytest.mark.parametrize("position", [0, -1, 3, 99])
@pytest.mark.parametrize("operation", ["edit", "delete"])
def test_missing_exercise_raises_exercise_not_found_error(
    writer, database_path, operation, position
):
    writer.save_routine(monday(PRESS, FONDOS), replace=False)
    before = snapshot(database_path)

    with pytest.raises(ExerciseNotFoundError) as raised:
        if operation == "edit":
            writer.edit_exercise("lunes", position, REMO)
        else:
            writer.delete_exercise("lunes", position)

    assert (raised.value.weekday, raised.value.position) == ("lunes", position)
    assert snapshot(database_path) == before


def test_errors_carry_only_day_and_position():
    for error in (
        RoutineDayTakenError("lunes"),
        RoutineNotFoundError("lunes"),
        ExerciseNotFoundError("lunes", 2),
    ):
        assert "Press" not in str(error)
        assert set(vars(error)) <= {"weekday", "position"}


def test_each_change_opens_and_closes_its_own_connection(
    writer, database_path, monkeypatch
):
    real_connect = sqlite3.connect
    opened = []

    def spy(*args, **kwargs):
        connection = real_connect(*args, **kwargs)
        opened.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", spy)

    writer.save_routine(monday(PRESS), replace=False)
    writer.delete_routine("lunes")
    with pytest.raises(RoutineNotFoundError):
        writer.delete_routine("lunes")

    assert len(opened) == 3
    for connection in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")


def test_relative_path_works(tmp_path, monkeypatch):
    initialize_database(tmp_path / "mango.db")
    monkeypatch.chdir(tmp_path)
    writer = SqliteTrainingWriter(Path("mango.db"))

    writer.save_routine(monday(PRESS), replace=False)

    assert SqliteTrainingReader(tmp_path / "mango.db").get_routine_for_weekday(
        "lunes"
    ) == monday(PRESS)
