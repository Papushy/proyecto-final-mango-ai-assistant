"""Propone o guarda el cambio que pide una llamada del modelo."""

import json
import logging
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.wording import collapse_spaces
from app.services.data_model.chat_message import ToolCall
from app.services.data_model.model_reply import ToolResult
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)
from app.services.model.invalid_change import InvalidChange
from app.services.routine_changes.confirmation import proposal_text
from app.services.routine_changes.plans import plan_change

STORE_ERRORS = (
    RoutineDayTakenError,
    RoutineNotFoundError,
    ExerciseNotFoundError,
)
_LOGGER = logging.getLogger(__name__)


def handle_change(
    reader: TrainingReader,
    writer: TrainingWriter,
    call: ToolCall,
    today: date,
    confirmation: str | None,
    avoided_joints: Sequence[str] = (),
) -> ToolResult:
    # Los errores no repiten los valores recibidos: pueden revelar datos de salud.
    if not isinstance(call.arguments, Mapping):
        return _error_result("Los argumentos deben ser un objeto")
    try:
        description, apply_change = plan_change(
            reader, call, today, avoided_joints
        )
    except InvalidChange as error:
        return _error_result(str(error))
    confirmed = confirmation is not None and collapse_spaces(
        proposal_text(description)
    ) in collapse_spaces(confirmation)
    if not confirmed:
        return _to_result(
            {
                "estado": "pendiente_de_confirmacion",
                "descripcion": description,
                "instruccion": (
                    "El cambio NO está guardado. El servidor enseña el cambio "
                    "al usuario y le pide confirmación; no digas que se ha "
                    "guardado."
                ),
            },
            proposed_change=description,
        )
    try:
        apply_change(writer)
    except STORE_ERRORS as error:
        return _error_result(store_error_message(error))
    log_applied(call.name)
    return _to_result(
        {"estado": "guardado", "descripcion": description},
        applied_change=description,
    )


def rejected_write_result() -> ToolResult:
    return _error_result(
        "Solo se procesa una función de escritura por mensaje; no se ha "
        "propuesto ni guardado nada con esta llamada"
    )


def log_applied(tool_name: str) -> None:
    _LOGGER.info("Cambio de rutina guardado: %s", tool_name)


def store_error_message(error: Exception) -> str:
    if isinstance(error, RoutineDayTakenError):
        reason = "el día ya tiene otra rutina"
    elif isinstance(error, RoutineNotFoundError):
        reason = "la rutina ya no existe"
    else:
        reason = "el ejercicio ya no existe"
    return f"No se ha guardado nada: {reason}. Pregunta al usuario qué hacer"


def _to_result(
    payload: Mapping[str, Any],
    *,
    proposed_change: str | None = None,
    applied_change: str | None = None,
) -> ToolResult:
    return ToolResult(
        json.dumps(payload, ensure_ascii=False),
        proposed_change=proposed_change,
        applied_change=applied_change,
    )


def _error_result(message: str) -> ToolResult:
    return _to_result({"error": message})
