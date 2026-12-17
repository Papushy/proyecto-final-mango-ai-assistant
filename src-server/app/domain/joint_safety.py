"""Articulaciones que el usuario quiere evitar y comprobación de lo propuesto.

El modelo no siempre filtra el catálogo, así que el servidor lo comprueba.
"""

import re
from collections.abc import Sequence
from typing import Protocol

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.wording import normalize_text

PROFESSIONAL_NOTICE = (
    "Aviso: para el ejercicio que te duela y consulta a un profesional antes "
    "de entrenar con molestias en una articulación."
)
# Palabras ya normalizadas (ver normalize_text).
_JOINT_PATTERNS = {
    "hombro": r"hombros?",
    "codo": r"codos?",
    "muneca": r"munecas?",
    "columna": r"columna",
    "cadera": r"caderas?",
    "rodilla": r"rodillas?",
    "tobillo": r"tobillos?",
}
_CONCERN = re.compile(
    r"\b(dolor(es)?|duelen?|doliendo|molestias?|molestan?|lesion\w*|lesionad\w*|"
    r"evitar|evita|cuidar|cargar|forzar|operad\w*|tendinitis|articulacion(es)?)\b"
)
_NO_CONCERN = re.compile(
    r"\b(no (me )?(duelen?|molestan?)|no tengo|sin (dolor|molestias|lesion\w*)|"
    r"ya no)\b"
)
STOP_TRAINING_NOTICE = "Consejo: Deja de entrenar y acude a un médico."
_PAIN = re.compile(r"\b(dolor(es)?|duelen?|doliendo|molestias?|molestan?)\b")
# En la respuesta a la entrevista, «hombros» tras estas palabras es un grupo.
_TRAINING = re.compile(r"\b(entrenar|trabajar|grupos?|musculos?|quiero)\b")
_NONE_ANSWERS = ("no", "nada", "ninguna", "ninguno")
_ASKS_JOINTS = re.compile(r"\b(articulacion\w*|dolor|molestias?|lesion\w*)\b")
# Líneas que prescriben un ejercicio: «3 series», «3x10», «10 repeticiones».
_PRESCRIPTION = re.compile(
    r"\d+\s*[x×]\s*\d+|\d+\s*(series|repeticiones|reps)\b|\b(series|repeticiones)\s*:",
    re.IGNORECASE,
)
# Con el catálogo entero, la lista no cabe en el contexto de un modelo local.
MAX_LISTED_PER_GROUP = 12
_NUMBERED = re.compile(r"^\s*\d+[.)]\s")


class Message(Protocol):
    """Lo que las reglas leen de un mensaje de la conversación."""

    role: str
    content: str


def joints_to_avoid(messages: Sequence[Message]) -> tuple[str, ...]:
    found: set[str] = set()
    previous = ""
    for message in messages:
        if message.role == "user":
            found.update(joints_in_message(message.content, previous))
        elif message.role == "assistant":
            previous = message.content
    return tuple(joint for joint in _JOINT_PATTERNS if joint in found)


def pain_again(messages: Sequence[Message]) -> bool:
    """Indica si el último mensaje habla de dolor y uno anterior ya lo hizo."""
    said = [m.content for m in messages if m.role == "user"]
    return (
        bool(said)
        and _mentions_pain(said[-1])
        and any(map(_mentions_pain, said[:-1]))
    )


def _mentions_pain(content: str) -> bool:
    return any(
        _PAIN.search(clause) and not _NO_CONCERN.search(clause)
        for clause in map(normalize_text, re.split(r"[,.;:\n]|\bpero\b", content))
    )


def joints_in_message(content: str, previous_reply: str) -> set[str]:
    clauses = [
        normalize_text(c) for c in re.split(r"[,.;:\n]|\bpero\b", content)
    ]
    # Una pregunta del asistente sobre articulaciones hace que baste nombrarlas.
    answering = bool(
        _ASKS_JOINTS.search(normalize_text(previous_reply))
    ) and not any(clause in _NONE_ANSWERS for clause in clauses)
    found = set()
    for clause in clauses:
        if _NO_CONCERN.search(clause):
            continue
        concern = bool(_CONCERN.search(clause))
        if not concern and not (answering and not _TRAINING.search(clause)):
            continue
        for joint, pattern in _JOINT_PATTERNS.items():
            if re.search(rf"\b{pattern}\b", clause):
                found.add(joint)
        if concern and re.search(r"\b(lumbar(es)?|espalda baja)\b", clause):
            found.add("columna")
    return found


def unsafe_proposal(
    content: str,
    allowed: Sequence[CatalogExerciseSummary],
    catalog: Sequence[CatalogExerciseSummary],
) -> bool:
    """Indica si el texto propone algo fuera de los ejercicios admitidos."""
    allowed_names = sorted(
        (normalize_text(e.name) for e in allowed), key=len, reverse=True
    )
    blocked_names = {normalize_text(e.name) for e in catalog} - set(allowed_names)
    rest = f" {normalize_text(content)} "
    for name in allowed_names:
        rest = rest.replace(f" {name} ", " | ")
    if any(f" {name} " in rest for name in blocked_names):
        return True
    # Cada prescripción debe nombrar un admitido en su línea o en la anterior;
    # así se detectan también los ejercicios inventados.
    # En una propuesta, lo mismo vale para cada elemento numerado.
    is_plan = bool(_PRESCRIPTION.search(content))
    previous = ""
    for line in filter(str.strip, content.splitlines()):
        if is_plan and _NUMBERED.match(line):
            text = f" {normalize_text(line)} "
        elif _PRESCRIPTION.search(line):
            text = f" {normalize_text(previous)} {normalize_text(line)} "
        else:
            previous = line
            continue
        if not any(f" {name} " in text for name in allowed_names):
            return True
        previous = line
    return False


def proposes_exercises(
    content: str, catalog: Sequence[CatalogExerciseSummary]
) -> bool:
    text = f" {normalize_text(content)} "
    return bool(_PRESCRIPTION.search(content)) or any(
        f" {normalize_text(e.name)} " in text for e in catalog
    )


def allowed_list(allowed: Sequence[CatalogExerciseSummary]) -> str:
    groups: dict[str, list[str]] = {}
    for exercise in allowed:
        groups.setdefault(exercise.primary_muscle_group, []).append(
            f"{exercise.name} ({exercise.equipment}, {exercise.level})"
        )
    return "\n".join(
        f"- {group}: {'; '.join(names[:MAX_LISTED_PER_GROUP])}"
        for group, names in groups.items()
    )
