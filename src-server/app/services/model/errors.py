class ModelUnavailableError(Exception):
    """El modelo no responde."""


class ModelNotFoundError(Exception):
    """El modelo no está descargado."""

    def __init__(self, model: str) -> None:
        super().__init__(model)
        self.model = model
