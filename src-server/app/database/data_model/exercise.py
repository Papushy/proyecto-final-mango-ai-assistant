from dataclasses import dataclass


@dataclass(frozen=True)
class Exercise:
    id: int
    routine_id: int
    name: str
    sets: int | None
    reps: int | None
    weight_kg: float | None
    order: int


def _to_exercise(row: tuple) -> Exercise:
    return Exercise(
        id=row[0],
        routine_id=row[1],
        name=row[2],
        sets=row[3],
        reps=row[4],
        weight_kg=row[5],
        order=row[6],
    )
