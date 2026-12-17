"""Vocabulario del negocio: cómo se comparan y se nombran rutinas y ejercicios."""

import re
import unicodedata

from app.domain.data_model.training import RoutineDetail, RoutineExercise

TODAY = "hoy"
_DAY_LABELS = {"miercoles": "miércoles", "sabado": "sábado"}
# El catálogo guarda los grupos sin tildes.
MUSCLE_LABELS = {
    "biceps": "bíceps",
    "triceps": "tríceps",
    "gluteos": "glúteos",
    "cuadriceps": "cuádriceps",
}


def normalize_text(text: str) -> str:
    # Minúsculas, sin tildes (la ñ pasa a n), signos como espacios y espacios
    # colapsados.
    decomposed = unicodedata.normalize("NFD", text.lower())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", plain).strip()


def collapse_spaces(text: str) -> str:
    # Solo se ignoran los espacios y saltos de línea; el resto del texto cuenta.
    return " ".join(text.split())


def day_label(weekday: str) -> str:
    return _DAY_LABELS.get(weekday, weekday)


def describe_exercise(exercise: RoutineExercise) -> str:
    return (
        f"{exercise.name}: "
        f"{describe_load(exercise.sets, exercise.reps, exercise.weight_kg)}"
    )


def describe_load(
    sets: int | None, reps: int | None, weight_kg: float | None
) -> str:
    """Lo que no está anotado se nombra como vacío."""
    if sets is None and reps is None:
        volume = "sin series ni repeticiones"
    else:
        volume = (
            f"{'sin' if sets is None else sets} series x "
            f"{'sin' if reps is None else reps} repeticiones"
        )
    return f"{volume}, {_describe_weight(weight_kg)}"


def describe_routine(routine: RoutineDetail) -> str:
    exercises = "".join(f"\n- {describe_exercise(e)}" for e in routine.exercises)
    return (
        f"«{routine.name}» del {day_label(routine.weekday)}"
        f" con estos ejercicios:{exercises}"
        if exercises
        else f"«{routine.name}» del {day_label(routine.weekday)} sin ejercicios"
    )


def _describe_weight(weight_kg: float | None) -> str:
    if weight_kg is None:
        return "sin peso"
    if float(weight_kg).is_integer():
        return f"{int(weight_kg)} kg"
    return f"{weight_kg} kg"
