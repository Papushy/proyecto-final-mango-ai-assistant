"""Llamada al modelo para que elija entre los ejercicios admitidos."""

from collections.abc import Sequence

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.joint_safety import allowed_list
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolDefinition
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.model.chat_model import ChatModel
from app.services.routine_recommendation.texts import OBJECTIVE_LABELS

PROPOSE_ROUTINE = "propose_routine"
PROPOSE_ROUTINE_TOOL = ToolDefinition(
    PROPOSE_ROUTINE,
    "Propone los ejercicios de la rutina, elegidos entre los admitidos.",
    {
        "type": "object",
        "properties": {
            "exercises": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "sets": {"type": "integer", "minimum": 1},
                        "reps": {"type": "integer", "minimum": 1},
                    },
                    "required": ["name", "sets", "reps"],
                },
            }
        },
        "required": ["exercises"],
    },
)


def ask_model(
    chat_model: ChatModel,
    criteria: RecommendationCriteria,
    candidates: Sequence[CatalogExerciseSummary],
    target: int,
) -> tuple[ToolCall, ...]:
    prompt = (
        "Eres un entrenador. Elige los ejercicios de una rutina y llama a "
        f"{PROPOSE_ROUTINE}. Objetivo: {OBJECTIVE_LABELS[criteria.objective]}. "
        f"Nivel: {criteria.level}. Elige {target} ejercicios, al menos uno de "
        "cada grupo, con sus series y repeticiones. Usa solo estos, con su "
        f"nombre exacto:\n{allowed_list(candidates)}"
    )
    try:
        reply = chat_model.chat(
            [
                ChatMessage("system", prompt),
                ChatMessage("user", "Propón la rutina."),
            ],
            (PROPOSE_ROUTINE_TOOL,),
        )
    except RuntimeError:
        # Sin respuesta válida el servidor completa la rutina.
        return ()
    return reply.tool_calls
