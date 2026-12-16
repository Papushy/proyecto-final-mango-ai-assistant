from collections import OrderedDict
from threading import Lock

from app.services.data_model.chat_message import ToolCall

MAX_PENDING_CHANGES = 20


def _collapse(text: str) -> str:
    return " ".join(text.split())


class PendingChanges:
    """Cambios propuestos sin confirmar, solo en memoria del servidor.

    Cada uno se identifica por el texto de su propuesta, que vuelve en el
    historial de la conversación.
    """

    def __init__(self) -> None:
        self._calls: OrderedDict[str, ToolCall] = OrderedDict()
        self._lock = Lock()

    def remember(self, proposal: str, call: ToolCall) -> None:
        key = _collapse(proposal)
        with self._lock:
            self._calls[key] = call
            self._calls.move_to_end(key)
            if len(self._calls) > MAX_PENDING_CHANGES:
                self._calls.popitem(last=False)

    def take(self, message: str) -> ToolCall | None:
        """Saca el cambio cuya propuesta aparece más abajo en el mensaje."""
        text = _collapse(message)
        with self._lock:
            found = [key for key in self._calls if key in text]
            if not found:
                return None
            return self._calls.pop(max(found, key=text.rfind))
