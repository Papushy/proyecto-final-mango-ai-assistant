from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogExercise:
    id: int
    name: str
    primary_muscle_group: str
    secondary_muscle_groups: tuple[str, ...]
    equipment: str
    level: str
    instructions: str
    joints: tuple[str, ...]


def _to_catalog_exercise(
    row: tuple,
    secondary_muscle_groups: tuple[str, ...],
    joints: tuple[str, ...],
) -> CatalogExercise:
    return CatalogExercise(
        id=row[0],
        name=row[1],
        primary_muscle_group=row[2],
        secondary_muscle_groups=secondary_muscle_groups,
        equipment=row[3],
        level=row[4],
        instructions=row[5],
        joints=joints,
    )
