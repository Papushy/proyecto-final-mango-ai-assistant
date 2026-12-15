from typing import Protocol

from app.services.data_model.training import RoutineDetail, RoutineExercise


class TrainingWriter(Protocol):
    """Escritura de rutinas y ejercicios; cada método es una transacción.

    Una posición empieza en 1. Los errores no llevan nombres ni valores.
    """

    def save_routine(self, routine: RoutineDetail, *, replace: bool) -> None:
        """Lanza RoutineDayTakenError si el día está ocupado y no hay replace."""
        ...

    def edit_routine(self, weekday: str, *, name: str, new_weekday: str) -> None: ...

    def delete_routine(self, weekday: str) -> None: ...

    def save_exercise(self, weekday: str, exercise: RoutineExercise) -> None: ...

    def edit_exercise(
        self, weekday: str, position: int, exercise: RoutineExercise
    ) -> None: ...

    def delete_exercise(self, weekday: str, position: int) -> None: ...
