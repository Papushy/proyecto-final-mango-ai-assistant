from dataclasses import dataclass

from app.services.data_model.training import RoutineDetail


@dataclass(frozen=True)
class RecommendationCriteria:
    """Lo elegido en el formulario. Las lesiones no salen de esta petición."""

    day: str
    objective: str
    equipment: tuple[str, ...]
    level: str
    muscle_groups: tuple[str, ...]
    injured_muscles: tuple[str, ...] = ()
    injured_joints: tuple[str, ...] = ()
    previous: tuple[str, ...] = ()


@dataclass(frozen=True)
class Recommendation:
    content: str
    routine: RoutineDetail | None = None
