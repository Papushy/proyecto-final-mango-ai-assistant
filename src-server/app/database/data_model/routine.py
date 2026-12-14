from dataclasses import dataclass


@dataclass(frozen=True)
class Routine:
    id: int
    weekday: str
    name: str


def _to_routine(row: tuple) -> Routine:
    return Routine(id=row[0], weekday=row[1], name=row[2])
