"""Reglas de una rutina."""

from app.domain.data_model.training import RoutineDetail
from app.domain.model.errors import RoutineFullError

MAX_NAME_LENGTH = 100
MAX_ROUTINE_EXERCISES = 20


def ensure_room_for_exercise(routine: RoutineDetail) -> None:
    if len(routine.exercises) >= MAX_ROUTINE_EXERCISES:
        raise RoutineFullError(MAX_ROUTINE_EXERCISES)
