from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.api.dependencies import get_training_reader, get_training_writer
from app.api.model.routines import (
    MAX_ROUTINE_EXERCISES,
    EditRoutineBody,
    RoutineExerciseIn,
    RoutineExerciseOut,
    RoutineOut,
    SaveRoutineBody,
    _validate_weekday,
)
from app.services.data_model.training import RoutineDetail, RoutineExercise
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)
from app.services.model.training_reader import TrainingReader
from app.services.model.training_writer import TrainingWriter

router = APIRouter(prefix="/routines", tags=["routines"])

WeekdayPath = Annotated[
    str,
    Path(description="Día de la semana (lunes–domingo, sin tildes)."),
]


def _routine_out(detail: RoutineDetail) -> RoutineOut:
    return RoutineOut(
        weekday=detail.weekday,
        name=detail.name,
        exercises=[
            RoutineExerciseOut(
                name=exercise.name,
                sets=exercise.sets,
                reps=exercise.reps,
                weight_kg=exercise.weight_kg,
            )
            for exercise in detail.exercises
        ],
    )


def _to_exercise(body: RoutineExerciseIn) -> RoutineExercise:
    return RoutineExercise(
        body.name, body.sets, body.reps, body.weight_kg
    )


def _handle_writer_error(error: Exception) -> None:
    if isinstance(error, RoutineNotFoundError):
        raise HTTPException(
            status_code=404, detail="Rutina no encontrada."
        ) from error
    if isinstance(error, ExerciseNotFoundError):
        raise HTTPException(
            status_code=404, detail="Ejercicio no encontrado."
        ) from error
    if isinstance(error, RoutineDayTakenError):
        raise HTTPException(
            status_code=409, detail="El día ya tiene otra rutina."
        ) from error
    raise error


def _validated_weekday(weekday: str) -> str:
    try:
        return _validate_weekday(weekday)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("", response_model=list[RoutineOut])
def list_routines(
    reader: TrainingReader = Depends(get_training_reader),
):
    return [_routine_out(detail) for detail in reader.get_routines()]


@router.get("/{weekday}", response_model=RoutineOut)
def get_routine(
    weekday: WeekdayPath,
    reader: TrainingReader = Depends(get_training_reader),
):
    weekday = _validated_weekday(weekday)
    detail = reader.get_routine_for_weekday(weekday)
    if detail is None:
        raise HTTPException(status_code=404, detail="Rutina no encontrada.")
    return _routine_out(detail)


@router.put("/{weekday}", response_model=RoutineOut)
def save_routine(
    weekday: WeekdayPath,
    body: SaveRoutineBody,
    replace: bool = Query(False),
    reader: TrainingReader = Depends(get_training_reader),
    writer: TrainingWriter = Depends(get_training_writer),
):
    weekday = _validated_weekday(weekday)
    routine = RoutineDetail(
        weekday,
        body.name,
        tuple(_to_exercise(item) for item in body.exercises),
    )
    try:
        writer.save_routine(routine, replace=replace)
    except (RoutineDayTakenError, RoutineNotFoundError) as error:
        _handle_writer_error(error)
    detail = reader.get_routine_for_weekday(weekday)
    if detail is None:
        raise HTTPException(status_code=404, detail="Rutina no encontrada.")
    return _routine_out(detail)


@router.patch("/{weekday}", response_model=RoutineOut)
def edit_routine(
    weekday: WeekdayPath,
    body: EditRoutineBody,
    reader: TrainingReader = Depends(get_training_reader),
    writer: TrainingWriter = Depends(get_training_writer),
):
    weekday = _validated_weekday(weekday)
    try:
        writer.edit_routine(
            weekday, name=body.name, new_weekday=body.new_weekday
        )
    except (
        RoutineDayTakenError,
        RoutineNotFoundError,
        ExerciseNotFoundError,
    ) as error:
        _handle_writer_error(error)
    detail = reader.get_routine_for_weekday(body.new_weekday)
    if detail is None:
        raise HTTPException(status_code=404, detail="Rutina no encontrada.")
    return _routine_out(detail)


@router.delete("/{weekday}", status_code=204)
def delete_routine(
    weekday: WeekdayPath,
    writer: TrainingWriter = Depends(get_training_writer),
):
    weekday = _validated_weekday(weekday)
    try:
        writer.delete_routine(weekday)
    except RoutineNotFoundError as error:
        _handle_writer_error(error)


@router.post("/{weekday}/exercises", response_model=RoutineOut, status_code=201)
def save_exercise(
    weekday: WeekdayPath,
    body: RoutineExerciseIn,
    reader: TrainingReader = Depends(get_training_reader),
    writer: TrainingWriter = Depends(get_training_writer),
):
    weekday = _validated_weekday(weekday)
    current = reader.get_routine_for_weekday(weekday)
    if current is None:
        raise HTTPException(status_code=404, detail="Rutina no encontrada.")
    if len(current.exercises) >= MAX_ROUTINE_EXERCISES:
        raise HTTPException(
            status_code=422,
            detail=(
                "La rutina admite como mucho "
                f"{MAX_ROUTINE_EXERCISES} ejercicios."
            ),
        )
    try:
        writer.save_exercise(weekday, _to_exercise(body))
    except (RoutineNotFoundError, ExerciseNotFoundError) as error:
        _handle_writer_error(error)
    detail = reader.get_routine_for_weekday(weekday)
    if detail is None:
        raise HTTPException(status_code=404, detail="Rutina no encontrada.")
    return _routine_out(detail)


@router.put(
    "/{weekday}/exercises/{position}",
    response_model=RoutineOut,
)
def edit_exercise(
    weekday: WeekdayPath,
    position: Annotated[int, Path(ge=1)],
    body: RoutineExerciseIn,
    reader: TrainingReader = Depends(get_training_reader),
    writer: TrainingWriter = Depends(get_training_writer),
):
    weekday = _validated_weekday(weekday)
    try:
        writer.edit_exercise(
            weekday, position, _to_exercise(body)
        )
    except (RoutineNotFoundError, ExerciseNotFoundError) as error:
        _handle_writer_error(error)
    detail = reader.get_routine_for_weekday(weekday)
    if detail is None:
        raise HTTPException(status_code=404, detail="Rutina no encontrada.")
    return _routine_out(detail)


@router.delete(
    "/{weekday}/exercises/{position}",
    status_code=204,
)
def delete_exercise(
    weekday: WeekdayPath,
    position: Annotated[int, Path(ge=1)],
    writer: TrainingWriter = Depends(get_training_writer),
):
    weekday = _validated_weekday(weekday)
    try:
        writer.delete_exercise(weekday, position)
    except (RoutineNotFoundError, ExerciseNotFoundError) as error:
        _handle_writer_error(error)