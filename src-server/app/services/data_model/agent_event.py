from dataclasses import dataclass
from typing import Literal

Outcome = Literal["completed", "failed", "cancelled"]


@dataclass
class AgentEvent:
    """Resultado de una petición al asistente. Sin texto ni datos del usuario."""

    action: str
    outcome: Outcome = "completed"
    error_code: str | None = None
    duration_ms: int = 0
