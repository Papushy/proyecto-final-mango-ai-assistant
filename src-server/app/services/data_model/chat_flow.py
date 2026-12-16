from dataclasses import dataclass
from typing import Literal

FlowIntent = Literal["recommend", "modify", "delete", "adapt"]
# "confirm": solo botones. "form": formulario. "popup": pregunta de sí o no, y
# el mensaje es la pregunta. En los tres no se puede escribir.
# "text": el flujo sigue por escrito.
FlowStep = Literal["confirm", "form", "text", "popup"]


@dataclass(frozen=True)
class ChatFlow:
    intent: FlowIntent
    step: FlowStep
    day: str | None = None
    # Días entre los que elegir cuando falta el de la rutina.
    days: tuple[str, ...] = ()
