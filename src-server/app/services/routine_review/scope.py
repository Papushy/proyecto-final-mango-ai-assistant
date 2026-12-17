"""Qué cambios se revisan en cada flujo."""

from app.services.data_model.chat_flow import ChatFlow
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
)

# En el orden en que se preguntan: borrar de atrás adelante y añadir después no
# mueve las posiciones pendientes, y cambiar el día va al final.
REVIEWED_TOOLS = (EDIT_EXERCISE, DELETE_EXERCISE, SAVE_EXERCISE, EDIT_ROUTINE)
REVIEW_INTENTS = ("modify", "adapt")
SKIPPED = "Hay cambios que no he podido preparar."


def tools_for(flow: ChatFlow) -> tuple[str, ...]:
    # Un ajuste para hoy no cambia el nombre ni el día de la rutina.
    if flow.intent == "adapt":
        return tuple(t for t in REVIEWED_TOOLS if t != EDIT_ROUTINE)
    return REVIEWED_TOOLS
