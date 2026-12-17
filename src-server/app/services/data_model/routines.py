"""Transferencias de rutinas entre la presentación y los casos de uso."""

from dataclasses import dataclass

from app.domain.data_model.training import WEEKDAYS

__all__ = ["WEEKDAYS", "ExerciseData", "RecommendationResult", "RoutineData"]


@dataclass(frozen=True)
class ExerciseData:
    name: str
    sets: int | None
    reps: int | None
    weight_kg: float | None


@dataclass(frozen=True)
class RoutineData:
    weekday: str
    name: str
    exercises: tuple[ExerciseData, ...]


@dataclass(frozen=True)
class RecommendationResult:
    content: str
    routine: RoutineData | None = None
