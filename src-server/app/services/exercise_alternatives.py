"""Datos del catálogo para que el modelo recomiende alternativas a un ejercicio.

El servidor reconoce el ejercicio que nombra el usuario y filtra el catálogo;
el modelo decide si se le pide una alternativa y redacta la respuesta.
"""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.model.training_reader import TrainingReader
from app.services.data_model.chat_message import ChatMessage
from app.domain.wording import MUSCLE_LABELS, normalize_text

_LEVELS = ("principiante", "intermedio", "avanzado")
MAX_SUGGESTIONS = 3
# Un nombre corto («sentadillas») identifica un ejercicio solo si casi todos
# los que empiezan así trabajan el mismo músculo; «press» o «curl» no.
MIN_FAMILY = 3
MIN_SAME_MUSCLE = 0.85
# «Recomiéndame otro»: pide una alternativa sin nombrar el ejercicio.
FOLLOW_UP = re.compile(r"\b(otro|otra|otros|otras|alternativas?)\b")
FOLLOW_UP_MESSAGES = 3
# Pide un ejercicio suelto, sin nombrar ninguno ni hablar de una rutina.
ASKS_EXERCISE = re.compile(r"\bejercicios?\b")
ASKS_SUGGESTION = re.compile(
    r"\b(recomiend\w*|otr[oa]s?|nuev[oa]s?|dime|dame|sugier\w*|alternativas?"
    r"|puedo|pueda|hacer)\b"
)
# El modelo no decide qué recomendar: lo decide el servidor. Sin esto contestaba
# que no podía recomendar nada sin saber más de la lesión.
NO_DECIDING = (
    " No decides tú qué recomendar: no pidas más datos sobre la lesión ni "
    "digas que no puedes; responde solo con esto."
)


@dataclass(frozen=True)
class AlternativesContext:
    """Lo que se añade a las instrucciones del modelo."""

    prompt: str
    # El ejercicio reconocido; nombrarlo en la respuesta no es proponerlo.
    exercise: CatalogExerciseSummary
    # Los únicos que se pueden proponer como alternativa.
    options: tuple[CatalogExerciseSummary, ...] = ()


def alternatives_context(
    training_reader: TrainingReader, content: str, joints: Sequence[str]
) -> AlternativesContext | None:
    """Los datos del ejercicio que nombra el texto, o None si no nombra ninguno."""
    catalog = _catalog(training_reader, ())
    exercise = find_exercise(catalog, content)
    if exercise is None:
        return None
    muscle = _label(exercise.primary_muscle_group)
    avoiding = f" sin cargar {' ni '.join(map(_label, joints))}" if joints else ""
    asking = (
        f"El usuario nombra el ejercicio «{exercise.name}» del catálogo, que "
        f"trabaja sobre todo {muscle}. Si pide cambiarlo, sustituirlo o una "
        "alternativa"
    )
    safe = _same_muscle(exercise, _catalog(training_reader, joints))
    if safe:
        options = tuple(safe[:MAX_SUGGESTIONS])
        names = "; ".join(e.name for e in options)
        return AlternativesContext(
            f"{asking}, recomienda solo estos ejercicios del catálogo, del mismo "
            f"músculo{avoiding}: {names}. No propongas otros.{NO_DECIDING}",
            exercise,
            options,
        )
    # Uno con material, para poder bajar el peso. Primero el que cargue menos
    # articulaciones a evitar y, a igualdad, el más fácil y el guiado.
    loaded = sorted(
        (
            e
            for e in _same_muscle(exercise, catalog)
            if e.equipment != "peso_corporal"
        ),
        key=lambda e: (
            len(set(joints) & set(e.joints)),
            _LEVELS.index(e.level),
            e.equipment != "maquina",
        ),
    )
    missing = f"En el catálogo no hay ningún otro ejercicio de {muscle}{avoiding}."
    if not joints or not loaded:
        return AlternativesContext(
            f"{asking}, dile que no hay ninguno y no propongas otros. {missing}",
            exercise,
        )
    option = loaded[0]
    painful = " y ".join(_label(j) for j in joints if j in option.joints)
    return AlternativesContext(
        f"{asking}: {missing} Díselo y ofrece solo «{option.name}», diciendo "
        f"claramente que SÍ carga {painful}: no lo llames seguro ni digas que "
        f"no carga {painful}. Aconséjale bajar considerablemente el "
        "peso respecto al que suele usar, sin dar cifras, y parar si nota "
        f"dolor.{NO_DECIDING}",
        exercise,
        (option,),
    )


def safe_suggestions(
    training_reader: TrainingReader,
    messages: Sequence[ChatMessage],
    joints: Sequence[str],
) -> str | None:
    """Ejercicios que no cargan lo que duele, si pide uno sin nombrarlo.

    Busca con el músculo principal del ejercicio que se cambia, el que nombró
    en un mensaje reciente; si no hay ninguno, con el músculo que nombre el
    texto o, a falta de los dos, con todos.
    """
    said = [m.content for m in messages if m.role == "user"]
    text = normalize_text(said[-1]) if said else ""
    if (
        not joints
        or "rutina" in text
        or ASKS_EXERCISE.search(text) is None
        or ASKS_SUGGESTION.search(text) is None
    ):
        return None
    catalog = _catalog(training_reader, ())
    allowed = _catalog(training_reader, joints)
    replaced = next(
        (
            exercise
            for earlier in reversed(said[-1 - FOLLOW_UP_MESSAGES :])
            if (exercise := find_exercise(catalog, earlier)) is not None
        ),
        None,
    )
    if replaced is not None:
        muscles = [replaced.primary_muscle_group]
    else:
        named = sorted(
            m
            for m in {e.primary_muscle_group for e in catalog}
            if normalize_text(_label(m)) in text
        )
        muscles = named or sorted({e.primary_muscle_group for e in allowed})
    avoiding = " ni ".join(map(_label, joints))
    lines = []
    for muscle in muscles:
        options = sorted(
            (
                e
                for e in allowed
                if e.primary_muscle_group == muscle
                and (replaced is None or e.name != replaced.name)
            ),
            key=lambda e: _LEVELS.index(e.level),
        )
        names = "; ".join(e.name for e in options)
        lines.append(f"- {_label(muscle)}: {names or f'ninguno sin cargar {avoiding}'}")
    return (
        f"Estos ejercicios del catálogo no cargan {avoiding}:\n"
        + "\n".join(lines)
        + "\nSi notas dolor al hacerlos, para y consulta a un profesional."
    )


def follow_up_context(
    training_reader: TrainingReader,
    messages: Sequence[ChatMessage],
    joints: Sequence[str],
) -> AlternativesContext | None:
    """El ejercicio de un mensaje anterior, si el último pide «otro» sin nombrarlo."""
    said = [m.content for m in messages if m.role == "user"]
    if not said or FOLLOW_UP.search(normalize_text(said[-1])) is None:
        return None
    for earlier in reversed(said[-1 - FOLLOW_UP_MESSAGES : -1]):
        context = alternatives_context(training_reader, earlier, joints)
        if context is not None:
            return context
    return None


def find_exercise(
    catalog: Sequence[CatalogExerciseSummary], content: str
) -> CatalogExerciseSummary | None:
    """El ejercicio del catálogo que nombra el texto, o None."""
    words = _singular(content)
    text = f" {' '.join(words)} "
    named = [e for e in catalog if f" {' '.join(_singular(e.name))} " in text]
    if named:
        return max(named, key=lambda e: len(e.name))
    # Nombre corto: las primeras palabras de varios ejercicios del mismo músculo.
    for size in (3, 2, 1):
        for start in range(len(words) - size + 1):
            prefix = words[start : start + size]
            family = [e for e in catalog if _singular(e.name)[:size] == prefix]
            if len(family) < (MIN_FAMILY if size == 1 else 2):
                continue
            muscle, count = Counter(
                e.primary_muscle_group for e in family
            ).most_common(1)[0]
            if count / len(family) >= MIN_SAME_MUSCLE:
                return min(
                    (e for e in family if e.primary_muscle_group == muscle),
                    key=lambda e: (_LEVELS.index(e.level), len(e.name)),
                )
    return None


def _same_muscle(
    exercise: CatalogExerciseSummary,
    exercises: Sequence[CatalogExerciseSummary],
) -> list[CatalogExerciseSummary]:
    """Otros ejercicios del mismo músculo principal, los más fáciles primero."""
    return sorted(
        (
            e
            for e in exercises
            if e.primary_muscle_group == exercise.primary_muscle_group
            and e.name != exercise.name
        ),
        key=lambda e: _LEVELS.index(e.level),
    )


def _singular(text: str) -> list[str]:
    return [_singular_word(word) for word in normalize_text(text).split()]


def _singular_word(word: str) -> str:
    # «flexiones» → «flexion», «sentadillas» → «sentadilla».
    if len(word) > 4 and word.endswith("es") and word[-3] not in "aeiou":
        return word[:-2]
    if len(word) > 3 and word.endswith("s"):
        return word[:-1]
    return word


def _label(name: str) -> str:
    return "muñeca" if name == "muneca" else MUSCLE_LABELS.get(name, name)


def _catalog(
    training_reader: TrainingReader, excluded_joints: Sequence[str]
) -> list[CatalogExerciseSummary]:
    return training_reader.get_catalog_exercises(
        muscle_group=None,
        equipment=None,
        level=None,
        excluded_joints=excluded_joints,
    )
