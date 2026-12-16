from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

FlowIntent = Literal["recommend", "modify", "delete", "adapt"]
# "confirm": solo botones. "form": formulario. "popup": pregunta de sí o no, y
# el mensaje es la pregunta. En los tres no se puede escribir.
# "text": el flujo sigue por escrito.
# "review": se pregunta por un cambio de rutina con Sí o No.
# "offer": se enseña la rutina ajustada y se pregunta si queda fija.
FlowStep = Literal["confirm", "form", "text", "popup", "review", "offer"]


@dataclass(frozen=True)
class RoutineChange:
    """Cambio de rutina pendiente: la función de escritura y sus argumentos."""

    tool: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class ChatFlow:
    intent: FlowIntent
    step: FlowStep
    day: str | None = None
    # Días entre los que elegir cuando falta el de la rutina.
    days: tuple[str, ...] = ()
    # Sin aplicar; en "review" se pregunta por el primero.
    changes: tuple[RoutineChange, ...] = ()
