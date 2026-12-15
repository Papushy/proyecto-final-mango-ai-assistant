from collections.abc import Sequence
from typing import Protocol

from app.services.data_model.training import (
    CatalogExerciseSummary,
    CatalogFilters,
    RoutineDetail,
)


class TrainingReader(Protocol):
    """Lectura de rutinas y catálogo.

    Un valor fuera del vocabulario lanza ValueError sin el valor recibido.
    """

    def get_routine_for_weekday(self, weekday: str) -> RoutineDetail | None: ...

    def get_routines(self) -> list[RoutineDetail]: ...

    def get_catalog_exercises(
        self,
        *,
        muscle_group: str | None,
        equipment: str | None,
        level: str | None,
        excluded_joints: Sequence[str],
    ) -> list[CatalogExerciseSummary]: ...

    def get_catalog_filters(self) -> CatalogFilters: ...
