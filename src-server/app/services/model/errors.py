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


class RoutineDayTakenError(Exception):
    """El día ya tiene otra rutina."""

    def __init__(self, weekday: str) -> None:
        super().__init__(weekday)
        self.weekday = weekday


class RoutineNotFoundError(Exception):
    """La rutina no existe."""

    def __init__(self, weekday: str) -> None:
        super().__init__(weekday)
        self.weekday = weekday


class ExerciseNotFoundError(Exception):
    """El ejercicio no existe en la rutina."""

    def __init__(self, weekday: str, position: int) -> None:
        super().__init__(weekday, position)
        self.weekday = weekday
        self.position = position
