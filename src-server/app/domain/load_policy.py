"""Qué series, repeticiones y peso puede escribir la IA.

Por defecto, ninguno. Se admiten si el usuario es principiante, si pide o dicta
ese dato, o si ya estaba anotado en ese ejercicio.
"""

import re
from collections.abc import Sequence

from app.domain.wording import normalize_text

LOAD_FIELDS = ("sets", "reps", "weight_kg")
GUIDANCE_NOTE = (
    "El peso que propongo es orientativo: empieza con uno que controles y "
    "ajústalo."
)
_TERMS = {
    "sets": r"series?",
    "reps": r"rep|reps|repeticion|repeticiones",
    "weight_kg": r"peso|pesos|kg|kilo|kilos|carga",
}
# «sin peso» o «no me des series» no piden el dato.
_REFUSED = re.compile(
    r"\b(sin|no (me )?(des|pongas|digas|quiero|incluyas))( (el|la|las|los))?"
    r"( (series?|repeticion|repeticiones|reps|peso|pesos|carga)( (ni|y))?)+"
)
# «3x10» dicta series y repeticiones.
_SCHEME = re.compile(r"\b\d+ ?x ?\d+\b")
_WEIGHT_GIVEN = re.compile(r"\d\s*(kg|kilo)", re.IGNORECASE)


def requested_fields(
    user_messages: Sequence[str], beginner: bool = False
) -> frozenset[str]:
    """Los datos que la IA puede escribir en esta conversación."""
    if beginner:
        return frozenset(LOAD_FIELDS)
    found: set[str] = set()
    for message in user_messages:
        text = _REFUSED.sub(" ", normalize_text(message))
        if _SCHEME.search(text):
            found.update(("sets", "reps"))
        found.update(
            field
            for field, terms in _TERMS.items()
            if re.search(rf"\b({terms})\b|\d({terms})\b", text)
        )
    return frozenset(found)


def dictated_weight(user_messages: Sequence[str]) -> bool:
    return any(_WEIGHT_GIVEN.search(message) for message in user_messages)
