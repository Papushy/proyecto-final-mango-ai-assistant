import logging
from typing import Any

from posthog import Posthog

from app.services.data_model.agent_event import AgentEvent
from app.services.model.agent_telemetry import AgentTelemetry

_LOGGER = logging.getLogger(__name__)

EVENT_NAME = "agent_request"
# Lista cerrada: el SDK añade sistema operativo y versiones, que no salen.
ALLOWED_PROPERTIES = frozenset(
    {"action", "outcome", "error_code", "duration_ms", "$geoip_disable", "$lib"}
)


def keep_allowed_properties(message: dict[str, Any]) -> dict[str, Any]:
    message["properties"] = {
        key: value
        for key, value in message.get("properties", {}).items()
        if key in ALLOWED_PROPERTIES
    }
    return message


class PosthogTelemetry(AgentTelemetry):
    def __init__(self, key: str, host: str, client_class=Posthog) -> None:
        self._client = client_class(
            key,
            host=host,
            disable_geoip=True,
            enable_exception_autocapture=False,
            timeout=3,
            max_retries=1,
            before_send=keep_allowed_properties,
        )

    def record(self, event: AgentEvent) -> None:
        properties: dict[str, Any] = {
            "action": event.action,
            "outcome": event.outcome,
            "duration_ms": event.duration_ms,
        }
        if event.error_code is not None:
            properties["error_code"] = event.error_code
        try:
            # Sin distinct_id ni perfil: cada evento es anónimo.
            self._client.capture(
                EVENT_NAME,
                properties=properties,
                options={"process_person_profile": False},
            )
        except Exception as error:
            _LOGGER.warning("No se pudo enviar el evento: %s", type(error).__name__)

    def shutdown(self) -> None:
        self._client.shutdown()


class NoTelemetry(AgentTelemetry):
    """Sin clave de PostHog no se envía nada."""

    def record(self, event: AgentEvent) -> None:
        pass

    def shutdown(self) -> None:
        pass
