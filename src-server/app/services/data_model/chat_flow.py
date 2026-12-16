from dataclasses import dataclass
from typing import Literal

FlowIntent = Literal["recommend", "modify", "delete", "adapt"]
# "confirm": solo botones, sin escribir. "text": el flujo sigue por escrito.
# "popup": pregunta de sí o no; el mensaje es la pregunta.
FlowStep = Literal["confirm", "text", "popup"]


@dataclass(frozen=True)
class ChatFlow:
    intent: FlowIntent
    step: FlowStep
    day: str | None = None
    # Días entre los que elegir cuando falta el de la rutina.
    days: tuple[str, ...] = ()
