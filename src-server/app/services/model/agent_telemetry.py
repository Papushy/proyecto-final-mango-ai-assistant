from typing import Protocol

from app.services.data_model.agent_event import AgentEvent


class AgentTelemetry(Protocol):
    """Envío de métricas de uso del agente."""

    def record(self, event: AgentEvent) -> None:
        """No lanza: un fallo al enviar no puede tumbar el chat."""
