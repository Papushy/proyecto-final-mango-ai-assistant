"""La propuesta de un cambio y el mensaje que la confirma."""

import re
from collections.abc import Sequence

from app.domain.wording import collapse_spaces, normalize_text
from app.services.data_model.chat_message import ChatMessage

PROPOSAL_PREFIX = "Cambio propuesto (todavía no está guardado):"
PROPOSAL_REQUEST = "Responde sí para confirmarlo o no para cancelarlo."
APPLIED_PREFIX = "Cambio guardado:"
# Lista cerrada, ya normalizada (ver normalize_text).
CONFIRMATIONS = (
    "si",
    "vale",
    "ok",
    "confirmo",
    "adelante",
    "de acuerdo",
    "hazlo",
    "dale",
    "guardalo",
    "guardala",
    "borralo",
    "borrala",
    "eliminalo",
    "eliminala",
)
# Palabras de cortesía que no cambian lo confirmado.
COURTESIES = ("por favor", "gracias")


def confirmation_for(messages: Sequence[ChatMessage]) -> str | None:
    """Devuelve el mensaje del asistente confirmado por el último del usuario."""
    if len(messages) < 2:
        return None
    last, previous = messages[-1], messages[-2]
    if last.role != "user" or previous.role != "assistant":
        return None
    # Una pregunta no confirma. Se mira el texto sin normalizar: normalize_text
    # borra los signos.
    if "?" in last.content or "¿" in last.content:
        return None
    words = normalize_text(last.content)
    if "no" in words.split():
        return None
    for confirmation in CONFIRMATIONS:
        if words == confirmation or words.startswith(f"{confirmation} "):
            # Sin una propuesta del servidor no hay nada que confirmar.
            if collapse_spaces(PROPOSAL_PREFIX) not in collapse_spaces(
                previous.content
            ):
                return None
            return previous.content
    return None


def is_plain_confirmation(text: str) -> bool:
    """Indica si el mensaje solo confirma, sin pedir nada más."""
    phrases = "|".join((*CONFIRMATIONS, *COURTESIES))
    return (
        "?" not in text
        and "¿" not in text
        and re.fullmatch(
            f"(?:(?:{phrases})(?: |$))+", normalize_text(text)
        )
        is not None
    )


def proposal_text(description: str) -> str:
    return f"{PROPOSAL_PREFIX}\n{description}\n{PROPOSAL_REQUEST}"
