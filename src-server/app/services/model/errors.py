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
    "ModelUnauthorizedError",
    "ModelUnavailableError",
    "RateLimitedError",
    "RoutineDayTakenError",
    "RoutineFullError",
    "RoutineNotFoundError",
]


class ModelUnavailableError(Exception):
    """El modelo no responde."""


class ModelNotFoundError(Exception):
    """El modelo no está disponible."""

    def __init__(self, model: str) -> None:
        super().__init__(model)
        self.model = model


class ModelUnauthorizedError(Exception):
    """Falta la clave del modelo o no es válida."""


class ModelTimeoutError(Exception):
    """El modelo tarda más de lo que se espera."""


class RateLimitedError(Exception):
    """Demasiadas peticiones seguidas."""
