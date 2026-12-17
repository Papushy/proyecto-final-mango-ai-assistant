from datetime import date

from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.services.data_model.chat_message import ToolCall
from app.services.routine_changes.corrections import keep_added
from app.services.routine_changes.tool_names import (
    EDIT_EXERCISE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
)

MONDAY = date(2026, 12, 14)
PRESS = RoutineExercise("Press de banca con barra", 4, 8, 60)
ROUTINES = (RoutineDetail("lunes", "Pecho", (PRESS,)),)
EDIT = ToolCall(
    EDIT_EXERCISE,
    {
        "routine": "lunes",
        "exercise": PRESS.name,
        "position": 1,
        "name": "Flexiones",
        "sets": 3,
        "reps": 12,
    },
)


def kept(call, message):
    return keep_added(ROUTINES, [call], message, MONDAY)[0]


def test_adding_never_replaces_an_exercise():
    call = kept(EDIT, "Añade flexiones a la rutina del lunes")

    assert call.name == SAVE_EXERCISE
    assert call.arguments == {
        "routine": "lunes",
        "name": "Flexiones",
        "sets": 3,
        "reps": 12,
    }


def test_explicit_replacement_and_added_sets_stay_as_edits():
    assert kept(EDIT, "Cambia el press por flexiones") == EDIT
    assert kept(EDIT, "Añade una serie al press") == EDIT


def test_replacing_the_routine_to_add_keeps_its_exercises():
    call = ToolCall(
        SAVE_ROUTINE,
        {
            "day": "lunes",
            "name": "Pecho",
            "replace": True,
            "exercises": [{"name": "Flexiones", "sets": 3, "reps": 12}],
        },
    )

    exercises = kept(call, "Añade flexiones el lunes").arguments["exercises"]

    assert [e["name"] for e in exercises] == [PRESS.name, "Flexiones"]
