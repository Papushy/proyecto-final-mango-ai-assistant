from app.domain.model.errors import (
    DomainError,
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineFullError,
    RoutineNotFoundError,
)

__all__ = [
    "DomainError",
    "ExerciseNotFoundError",
    "ModelNotFoundError",
    "ModelUnavailableError",
    "ModelWithoutToolsError",
    "RoutineDayTakenError",
    "RoutineFullError",
    "RoutineNotFoundError",
    "UsageStoreError",
]


class ModelUnavailableError(Exception):
    """El modelo no responde."""


class ModelNotFoundError(Exception):
    """El modelo no está descargado."""

    def __init__(self, model: str) -> None:
        super().__init__(model)
        self.model = model


class ModelWithoutToolsError(Exception):
    """El modelo no admite funciones."""

    def __init__(self, model: str) -> None:
        super().__init__(model)
        self.model = model


class UsageStoreError(Exception):
    """El consumo no se pudo guardar."""
