from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from app.services.data_model.routines import WEEKDAYS

MAX_NAME_LENGTH = 100
MAX_ROUTINE_EXERCISES = 20

WeekdayName = Annotated[
    str,
    Field(
        description="Día de la semana en minúsculas, sin tildes.",
        examples=["lunes"],
    ),
]


def _validate_weekday(value: str) -> str:
    if value not in WEEKDAYS:
        raise ValueError(
            f"weekday debe ser uno de: {', '.join(WEEKDAYS)}"
        )
    return value


class RoutineExerciseIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    sets: int | None = Field(default=None, gt=0)
    reps: int | None = Field(default=None, gt=0)
    weight_kg: float | None = Field(default=None, ge=0)

    @field_validator("weight_kg")
    @classmethod
    def _reject_non_finite_weight(cls, value: float | None) -> float | None:
        if value is not None and value == float("inf"):
            raise ValueError("weight_kg debe ser finito")
        return value


class RoutineExerciseOut(BaseModel):
    name: str
    sets: int | None
    reps: int | None
    weight_kg: float | None


class SaveRoutineBody(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    exercises: list[RoutineExerciseIn] = Field(
        min_length=1, max_length=MAX_ROUTINE_EXERCISES
    )


class EditRoutineBody(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    new_weekday: WeekdayName

    @field_validator("new_weekday")
    @classmethod
    def _weekday(cls, value: str) -> str:
        return _validate_weekday(value)


class RoutineOut(BaseModel):
    weekday: str
    name: str
    exercises: list[RoutineExerciseOut]