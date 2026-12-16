"""Catálogo de errores de dominio: cada uno con un código estable."""


class DomainError(Exception):
    """Fallo de negocio."""

    code: str


class RoutineDayTakenError(DomainError):
    """El día ya tiene otra rutina."""

    code = "routine_day_taken"

    def __init__(self, weekday: str) -> None:
        super().__init__(weekday)
        self.weekday = weekday


class RoutineNotFoundError(DomainError):
    """La rutina no existe."""

    code = "routine_not_found"

    def __init__(self, weekday: str) -> None:
        super().__init__(weekday)
        self.weekday = weekday


class ExerciseNotFoundError(DomainError):
    """El ejercicio no existe en la rutina."""

    code = "exercise_not_found"

    def __init__(self, weekday: str, position: int) -> None:
        super().__init__(weekday, position)
        self.weekday = weekday
        self.position = position


class RoutineFullError(DomainError):
    """La rutina ya tiene el máximo de ejercicios."""

    code = "routine_full"

    def __init__(self, limit: int) -> None:
        super().__init__(limit)
        self.limit = limit
