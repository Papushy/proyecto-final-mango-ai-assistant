"""Funciones que se le ofrecen al modelo."""

from app.domain.data_model.training import WEEKDAYS, CatalogFilters
from app.domain.wording import TODAY
from app.services.data_model.model_reply import ToolDefinition
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    DELETE_ROUTINE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
)

GET_ROUTINE_FOR_DAY = "get_routine_for_day"
GET_CATALOG_EXERCISES = "get_catalog_exercises"


def build_tools(
    filters: CatalogFilters,
) -> tuple[ToolDefinition, ...]:
    routine_tool = ToolDefinition(
        GET_ROUTINE_FOR_DAY,
        "Consulta la rutina guardada de un día de la semana, con sus "
        "ejercicios, series, repeticiones y peso.",
        {
            "type": "object",
            "properties": {
                "day": {
                    "type": "string",
                    "enum": [TODAY, *WEEKDAYS],
                    "description": "Día de la semana que se consulta, u hoy.",
                }
            },
            "required": ["day"],
        },
    )
    catalog_tool = ToolDefinition(
        GET_CATALOG_EXERCISES,
        "Consulta ejercicios del catálogo para recomendarlos.",
        {
            "type": "object",
            "properties": {
                "muscle_group": {
                    "type": "string",
                    "enum": list(filters.muscle_groups),
                    "description": "Grupo muscular principal.",
                },
                "equipment": {
                    "type": "string",
                    "enum": list(filters.equipment),
                    "description": "Material disponible.",
                },
                "level": {
                    "type": "string",
                    "enum": list(filters.levels),
                    "description": "Nivel del ejercicio.",
                },
                "excluded_joints": {
                    "type": "array",
                    "items": {"type": "string", "enum": list(filters.joints)},
                    "description": (
                        "Articulaciones a evitar, por ejemplo si hay dolor."
                    ),
                },
            },
        },
    )
    return routine_tool, catalog_tool, *_build_write_tools()


def _build_write_tools() -> tuple[ToolDefinition, ...]:
    routine_reference = {
        "type": "string",
        "description": (
            "Rutina: un día de la semana, hoy o el nombre de la rutina."
        ),
    }
    day = {
        "type": "string",
        "enum": [TODAY, *WEEKDAYS],
        "description": "Día de la semana, u hoy.",
    }
    name = {"type": "string", "maxLength": 100}
    only_if_asked = " Omítelo si el usuario no lo pidió ni lo dijo."
    sets = {
        "type": "integer",
        "minimum": 1,
        "description": "Series." + only_if_asked,
    }
    reps = {
        "type": "integer",
        "minimum": 1,
        "description": "Repeticiones." + only_if_asked,
    }
    weight = {
        "type": ["number", "null"],
        "minimum": 0,
        "description": "Peso en kg, o null si no lleva peso." + only_if_asked,
    }
    exercise_values = {
        "name": {**name, "description": "Nombre del ejercicio."},
        "sets": sets,
        "reps": reps,
        "weight_kg": weight,
    }
    exercise_reference = {
        "type": "string",
        "description": "Nombre de un ejercicio de esa rutina.",
    }
    exercise_position = {
        "type": "integer",
        "minimum": 1,
        "description": (
            "Posición del ejercicio en la rutina, desde 1, cuando el nombre "
            "no basta o hay varios con el mismo nombre."
        ),
    }
    confirmation_note = (
        " Primero se propone al usuario y no se guarda hasta que confirme; "
        "tras la confirmación, vuelve a llamar con los mismos argumentos."
    )
    return (
        ToolDefinition(
            SAVE_ROUTINE,
            "Guarda una rutina con sus ejercicios en un día de la semana."
            + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "day": day,
                    "name": {**name, "description": "Nombre de la rutina."},
                    "exercises": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 20,
                        "items": {
                            "type": "object",
                            "properties": exercise_values,
                            "required": ["name"],
                        },
                    },
                    "replace": {
                        "type": "boolean",
                        "description": (
                            "Solo si el usuario eligió reemplazar la rutina "
                            "que ya ocupa ese día."
                        ),
                    },
                },
                "required": ["day", "name", "exercises"],
            },
        ),
        ToolDefinition(
            EDIT_ROUTINE,
            "Cambia el nombre y el día de una rutina guardada." + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "routine": routine_reference,
                    "name": {**name, "description": "Nombre nuevo."},
                    "day": {**day, "description": "Día nuevo, u hoy."},
                },
                "required": ["routine", "name", "day"],
            },
        ),
        ToolDefinition(
            DELETE_ROUTINE,
            "Elimina una rutina guardada con sus ejercicios." + confirmation_note,
            {
                "type": "object",
                "properties": {"routine": routine_reference},
                "required": ["routine"],
            },
        ),
        ToolDefinition(
            SAVE_EXERCISE,
            "Guarda un ejercicio al final de una rutina guardada."
            + confirmation_note,
            {
                "type": "object",
                "properties": {"routine": routine_reference, **exercise_values},
                "required": ["routine", "name"],
            },
        ),
        ToolDefinition(
            EDIT_EXERCISE,
            "Cambia un ejercicio de una rutina guardada; da solo los valores "
            "que cambian." + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "routine": routine_reference,
                    "exercise": exercise_reference,
                    "position": exercise_position,
                    **exercise_values,
                },
                "required": ["routine", "exercise", "name"],
            },
        ),
        ToolDefinition(
            DELETE_EXERCISE,
            "Elimina un ejercicio de una rutina guardada." + confirmation_note,
            {
                "type": "object",
                "properties": {
                    "routine": routine_reference,
                    "exercise": exercise_reference,
                    "position": exercise_position,
                },
                "required": ["routine", "exercise"],
            },
        ),
    )
