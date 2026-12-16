from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.services.data_model.routines import ExerciseData, RoutineData


class RoutineMapping:
    """Traduce entre los tipos del dominio y las transferencias."""

    @staticmethod
    def to_data(detail: RoutineDetail) -> RoutineData:
        return RoutineData(
            detail.weekday,
            detail.name,
            tuple(
                ExerciseData(e.name, e.sets, e.reps, e.weight_kg)
                for e in detail.exercises
            ),
        )

    @staticmethod
    def to_exercise(data: ExerciseData) -> RoutineExercise:
        return RoutineExercise(data.name, data.sets, data.reps, data.weight_kg)
