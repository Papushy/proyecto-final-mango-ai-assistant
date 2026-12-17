from dataclasses import dataclass

from app.domain.data_model.training import RoutineDetail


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
    beginner: bool = False
    include_loads: bool = False


@dataclass(frozen=True)
class Recommendation:
    content: str
    routine: RoutineDetail | None = None
