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
    "ModelTimeoutError",
    "ModelUnavailableError",
    "ModelWithoutToolsError",
    "RateLimitedError",
    "RoutineDayTakenError",
    "RoutineFullError",
    "RoutineNotFoundError",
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


class ModelTimeoutError(Exception):
    """El modelo tarda más de lo que se espera."""


class RateLimitedError(Exception):
    """Demasiadas peticiones seguidas."""
