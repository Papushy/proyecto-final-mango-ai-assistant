import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from app.database.dao import exercise_catalog, exercises, routines
from app.services.data_model.training import (
    CatalogExerciseSummary,
    CatalogFilters,
    RoutineDetail,
    RoutineExercise,
)
from app.services.model.training_reader import TrainingReader


_WEEKDAY_ORDER = (
    "lunes",
    "martes",
    "miercoles",
    "jueves",
    "viernes",
    "sabado",
    "domingo",
)


class SqliteTrainingReader(TrainingReader):
    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    def get_routine_for_weekday(self, weekday: str) -> RoutineDetail | None:
        with self._connect() as connection:
            routine = routines.get_routine_by_weekday(connection, weekday)
            if routine is None:
                return None
            rows = exercises.get_exercises_by_routine_id(connection, routine.id)
        return RoutineDetail(
            weekday=routine.weekday,
            name=routine.name,
            exercises=tuple(
                RoutineExercise(row.name, row.sets, row.reps, row.weight_kg)
                for row in rows
            ),
        )

    def get_routines(self) -> list[RoutineDetail]:
        with self._connect() as connection:
            rows = routines.get_routines(connection)
            details = [
                RoutineDetail(
                    weekday=routine.weekday,
                    name=routine.name,
                    exercises=tuple(
                        RoutineExercise(
                            exercise.name,
                            exercise.sets,
                            exercise.reps,
                            exercise.weight_kg,
                        )
                        for exercise in exercises.get_exercises_by_routine_id(
                            connection, routine.id
                        )
                    ),
                )
                for routine in rows
            ]
        return sorted(details, key=lambda detail: _WEEKDAY_ORDER.index(detail.weekday))

    def get_catalog_exercises(
        self,
        *,
        muscle_group: str | None,
        equipment: str | None,
        level: str | None,
        excluded_joints: Sequence[str],
    ) -> list[CatalogExerciseSummary]:
        with self._connect() as connection:
            rows = exercise_catalog.get_catalog_exercises(
                connection,
                muscle_group=muscle_group,
                equipment=equipment,
                level=level,
                excluded_joints=excluded_joints,
            )
        return [
            CatalogExerciseSummary(
                name=row.name,
                primary_muscle_group=row.primary_muscle_group,
                equipment=row.equipment,
                level=row.level,
                joints=row.joints,
            )
            for row in rows
        ]

    def get_catalog_filters(self) -> CatalogFilters:
        return CatalogFilters(
            muscle_groups=exercise_catalog.MUSCLE_GROUPS,
            equipment=exercise_catalog.EQUIPMENT,
            levels=exercise_catalog.LEVELS,
            joints=exercise_catalog.JOINTS,
        )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # Solo lectura: si la base no existe, falla en vez de crearla.
        # as_uri() solo admite rutas absolutas.
        uri = f"{self._database_path.resolve().as_uri()}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        try:
            yield connection
        finally:
            connection.close()
