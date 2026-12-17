from dataclasses import dataclass

# En el orden de date.weekday().
WEEKDAYS = (
    "lunes",
    "martes",
    "miercoles",
    "jueves",
    "viernes",
    "sabado",
    "domingo",
)


@dataclass(frozen=True)
class RoutineExercise:
    name: str
    sets: int | None
    reps: int | None
    weight_kg: float | None


@dataclass(frozen=True)
class RoutineDetail:
    weekday: str
    name: str
    exercises: tuple[RoutineExercise, ...]


@dataclass(frozen=True)
class CatalogExerciseSummary:
    name: str
    primary_muscle_group: str
    equipment: str
    level: str
    joints: tuple[str, ...]
    secondary_muscle_groups: tuple[str, ...] = ()


@dataclass(frozen=True)
class CatalogFilters:
    muscle_groups: tuple[str, ...]
    equipment: tuple[str, ...]
    levels: tuple[str, ...]
    joints: tuple[str, ...]
