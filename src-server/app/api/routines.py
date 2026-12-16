from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.api.dependencies import get_routine_service
from app.api.model.routines import (
    EditRoutineBody,
    RoutineExerciseIn,
    RoutineExerciseOut,
    RoutineOut,
    SaveRoutineBody,
    _validate_weekday,
)
from app.services.data_model.routines import ExerciseData, RoutineData
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineFullError,
    RoutineNotFoundError,
)
from app.services.model.routine_service import RoutineService

router = APIRouter(prefix="/routines", tags=["routines"])

WeekdayPath = Annotated[
    str,
    Path(description="Día de la semana (lunes–domingo, sin tildes)."),
]


def _routine_out(data: RoutineData) -> RoutineOut:
    return RoutineOut(
        weekday=data.weekday,
        name=data.name,
        exercises=[
            RoutineExerciseOut(
                name=exercise.name,
                sets=exercise.sets,
                reps=exercise.reps,
                weight_kg=exercise.weight_kg,
            )
            for exercise in data.exercises
        ],
    )


def _to_exercise(body: RoutineExerciseIn) -> ExerciseData:
    return ExerciseData(body.name, body.sets, body.reps, body.weight_kg)


@contextmanager
def _domain_errors() -> Iterator[None]:
    """Traduce los errores de dominio al protocolo."""
    try:
        yield
    except RoutineNotFoundError as error:
        raise HTTPException(
            status_code=404, detail="Rutina no encontrada."
        ) from error
    except ExerciseNotFoundError as error:
        raise HTTPException(
            status_code=404, detail="Ejercicio no encontrado."
        ) from error
    except RoutineDayTakenError as error:
        raise HTTPException(
            status_code=409, detail="El día ya tiene otra rutina."
        ) from error
    except RoutineFullError as error:
        raise HTTPException(
            status_code=422,
            detail=f"La rutina admite como mucho {error.limit} ejercicios.",
        ) from error


def _validated_weekday(weekday: str) -> str:
    try:
        return _validate_weekday(weekday)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("", response_model=list[RoutineOut])
def list_routines(
    service: RoutineService = Depends(get_routine_service),
):
    return [_routine_out(item) for item in service.list_routines()]

@router.get("/{weekday}", response_model=RoutineOut)
def get_routine(
    weekday: WeekdayPath,
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    with _domain_errors():
        return _routine_out(service.get_routine(weekday))

@router.put("/{weekday}", response_model=RoutineOut)
def save_routine(
    weekday: WeekdayPath,
    body: SaveRoutineBody,
    replace: bool = Query(False),
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    exercises = tuple(_to_exercise(item) for item in body.exercises)
    with _domain_errors():
        return _routine_out(
            service.save_routine(weekday, body.name, exercises, replace=replace)
        )

@router.patch("/{weekday}", response_model=RoutineOut)
def edit_routine(
    weekday: WeekdayPath,
    body: EditRoutineBody,
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    with _domain_errors():
        return _routine_out(
            service.edit_routine(
                weekday, name=body.name, new_weekday=body.new_weekday
            )
        )

@router.delete("/{weekday}", status_code=204)
def delete_routine(
    weekday: WeekdayPath,
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    with _domain_errors():
        service.delete_routine(weekday)

@router.post("/{weekday}/exercises", response_model=RoutineOut, status_code=201)
def save_exercise(
    weekday: WeekdayPath,
    body: RoutineExerciseIn,
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    with _domain_errors():
        return _routine_out(service.save_exercise(weekday, _to_exercise(body)))

@router.put(
    "/{weekday}/exercises/{position}",
    response_model=RoutineOut,
)
def edit_exercise(
    weekday: WeekdayPath,
    position: Annotated[int, Path(ge=1)],
    body: RoutineExerciseIn,
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    with _domain_errors():
        return _routine_out(
            service.edit_exercise(weekday, position, _to_exercise(body))
        )

@router.delete(
    "/{weekday}/exercises/{position}",
    status_code=204,
)
def delete_exercise(
    weekday: WeekdayPath,
    position: Annotated[int, Path(ge=1)],
    service: RoutineService = Depends(get_routine_service),
):
    weekday = _validated_weekday(weekday)
    with _domain_errors():
        service.delete_exercise(weekday, position)
