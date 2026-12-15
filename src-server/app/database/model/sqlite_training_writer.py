import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.database.dao import exercises, routines
from app.services.data_model.training import RoutineDetail, RoutineExercise
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)
from app.services.model.training_writer import TrainingWriter


class SqliteTrainingWriter(TrainingWriter):
    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    def save_routine(self, routine: RoutineDetail, *, replace: bool) -> None:
        with self._transaction() as connection:
            if replace:
                existing = routines.get_routine_by_weekday(connection, routine.weekday)
                if existing is not None:
                    routines.delete_routine(connection, existing.id)
            try:
                created = routines.create_routine(
                    connection, weekday=routine.weekday, name=routine.name
                )
            except sqlite3.IntegrityError as error:
                raise RoutineDayTakenError(routine.weekday) from error
            for position, exercise in enumerate(routine.exercises, start=1):
                _create_exercise(connection, created.id, exercise, position)

    def edit_routine(self, weekday: str, *, name: str, new_weekday: str) -> None:
        with self._transaction() as connection:
            routine = _find_routine(connection, weekday)
            try:
                routines.update_routine(
                    connection, routine.id, weekday=new_weekday, name=name
                )
            except sqlite3.IntegrityError as error:
                raise RoutineDayTakenError(new_weekday) from error

    def delete_routine(self, weekday: str) -> None:
        with self._transaction() as connection:
            routines.delete_routine(connection, _find_routine(connection, weekday).id)

    def save_exercise(self, weekday: str, exercise: RoutineExercise) -> None:
        with self._transaction() as connection:
            routine = _find_routine(connection, weekday)
            current = exercises.get_exercises_by_routine_id(connection, routine.id)
            order = max((row.order for row in current), default=0) + 1
            _create_exercise(connection, routine.id, exercise, order)

    def edit_exercise(
        self, weekday: str, position: int, exercise: RoutineExercise
    ) -> None:
        with self._transaction() as connection:
            routine = _find_routine(connection, weekday)
            row = _find_exercise(connection, routine.id, weekday, position)
            exercises.update_exercise(
                connection,
                row.id,
                routine_id=routine.id,
                name=exercise.name,
                sets=exercise.sets,
                reps=exercise.reps,
                weight_kg=exercise.weight_kg,
                order=row.order,
            )

    def delete_exercise(self, weekday: str, position: int) -> None:
        with self._transaction() as connection:
            routine = _find_routine(connection, weekday)
            row = _find_exercise(connection, routine.id, weekday, position)
            exercises.delete_exercise(connection, row.id)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        # Lectura y escritura sin crear la base: si no existe, falla.
        # as_uri() solo admite rutas absolutas.
        uri = f"{self._database_path.resolve().as_uri()}?mode=rw"
        connection = sqlite3.connect(uri, uri=True)
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()


def _find_routine(connection: sqlite3.Connection, weekday: str):
    routine = routines.get_routine_by_weekday(connection, weekday)
    if routine is None:
        raise RoutineNotFoundError(weekday)
    return routine


def _find_exercise(
    connection: sqlite3.Connection, routine_id: int, weekday: str, position: int
):
    rows = exercises.get_exercises_by_routine_id(connection, routine_id)
    if not 1 <= position <= len(rows):
        raise ExerciseNotFoundError(weekday, position)
    return rows[position - 1]


def _create_exercise(
    connection: sqlite3.Connection,
    routine_id: int,
    exercise: RoutineExercise,
    order: int,
) -> None:
    exercises.create_exercise(
        connection,
        routine_id=routine_id,
        name=exercise.name,
        sets=exercise.sets,
        reps=exercise.reps,
        weight_kg=exercise.weight_kg,
        order=order,
    )
