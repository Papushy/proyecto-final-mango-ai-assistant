from app.domain.data_model.training import RoutineDetail
from app.domain.model.errors import RoutineNotFoundError
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.routine_rules import ensure_room_for_exercise
from app.services.data_model.routines import ExerciseData, RoutineData
from app.services.model.routine_mapping import RoutineMapping


class RoutineService:
    """Casos de uso de rutinas sin conversación: consultar, guardar, editar y
    eliminar. Cada escritura es una sola operación atómica del repositorio."""

    def __init__(self, reader: TrainingReader, writer: TrainingWriter) -> None:
        self._reader = reader
        self._writer = writer

    def list_routines(self) -> list[RoutineData]:
        return [RoutineMapping.to_data(d) for d in self._reader.get_routines()]

    def get_routine(self, weekday: str) -> RoutineData:
        return RoutineMapping.to_data(self._find(weekday))

    def save_routine(
        self,
        weekday: str,
        name: str,
        exercises: tuple[ExerciseData, ...],
        *,
        replace: bool,
    ) -> RoutineData:
        routine = RoutineDetail(
            weekday, name, tuple(map(RoutineMapping.to_exercise, exercises))
        )
        self._writer.save_routine(routine, replace=replace)
        return self.get_routine(weekday)

    def edit_routine(
        self, weekday: str, *, name: str, new_weekday: str
    ) -> RoutineData:
        self._writer.edit_routine(weekday, name=name, new_weekday=new_weekday)
        return self.get_routine(new_weekday)

    def delete_routine(self, weekday: str) -> None:
        self._writer.delete_routine(weekday)

    def save_exercise(self, weekday: str, exercise: ExerciseData) -> RoutineData:
        ensure_room_for_exercise(self._find(weekday))
        self._writer.save_exercise(weekday, RoutineMapping.to_exercise(exercise))
        return self.get_routine(weekday)

    def edit_exercise(
        self, weekday: str, position: int, exercise: ExerciseData
    ) -> RoutineData:
        self._writer.edit_exercise(
            weekday, position, RoutineMapping.to_exercise(exercise)
        )
        return self.get_routine(weekday)

    def delete_exercise(self, weekday: str, position: int) -> None:
        self._writer.delete_exercise(weekday, position)

    def _find(self, weekday: str) -> RoutineDetail:
        detail = self._reader.get_routine_for_weekday(weekday)
        if detail is None:
            raise RoutineNotFoundError(weekday)
        return detail
