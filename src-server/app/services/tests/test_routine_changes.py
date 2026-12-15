import json
import logging
from datetime import date

import pytest

from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.training import RoutineDetail, RoutineExercise
from app.services.model.errors import (
    ExerciseNotFoundError,
    RoutineDayTakenError,
    RoutineNotFoundError,
)
from app.services.routine_changes import (
    CONFIRMATIONS,
    PROPOSAL_PREFIX,
    DELETE_EXERCISE,
    DELETE_ROUTINE,
    EDIT_EXERCISE,
    EDIT_ROUTINE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
    WRITE_TOOLS,
    confirmation_for,
    handle_change,
    proposal_text,
    rejected_write_result,
)

MONDAY = date(2026, 12, 14)
SECRET_VALUE = "valor-secreto-rodilla"
PROPOSAL = proposal_text("Borrar la rutina del lunes")


class FakeReader:
    def __init__(self, *routines):
        self.routines = list(routines)

    def get_routines(self):
        return list(self.routines)


class FakeWriter:
    """Escritor en memoria: anota las llamadas y puede fallar a propósito."""

    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def _record(self, operation, *args, **kwargs):
        self.calls.append((operation, args, kwargs))
        if self.error:
            raise self.error

    def save_routine(self, routine, *, replace):
        self._record("save_routine", routine, replace=replace)

    def edit_routine(self, weekday, *, name, new_weekday):
        self._record("edit_routine", weekday, name=name, new_weekday=new_weekday)

    def delete_routine(self, weekday):
        self._record("delete_routine", weekday)

    def save_exercise(self, weekday, exercise):
        self._record("save_exercise", weekday, exercise)

    def edit_exercise(self, weekday, position, exercise):
        self._record("edit_exercise", weekday, position, exercise)

    def delete_exercise(self, weekday, position):
        self._record("delete_exercise", weekday, position)


def monday_routine(name="Empuje"):
    return RoutineDetail(
        "lunes",
        name,
        (
            RoutineExercise("Press banca", 4, 8, 60.0),
            RoutineExercise("Fondos", 3, 10, None),
            RoutineExercise("Press militar", 3, 8, 32.5),
        ),
    )


def tuesday_routine(name="Espalda"):
    return RoutineDetail("martes", name, (RoutineExercise("Remo", 4, 8, 50.0),))


NEW_EXERCISES = [
    {"name": "Sentadilla", "sets": 4, "reps": 6, "weight_kg": 80},
    {"name": "Plancha", "sets": 3, "reps": 1, "weight_kg": None},
]


def handle(name, arguments, *routines, writer=None, confirmation=None, today=MONDAY):
    writer = writer if writer is not None else FakeWriter()
    result = handle_change(
        FakeReader(*routines), writer, ToolCall(name, arguments), today, confirmation
    )
    return result, writer


def payload(result):
    return json.loads(result.content)


def propose(name, arguments, *routines, today=MONDAY):
    result, writer = handle(name, arguments, *routines, today=today)
    assert result.proposed_change
    assert writer.calls == []
    return result.proposed_change


def test_save_routine_without_confirmation_only_proposes():
    arguments = {"day": "lunes", "name": "Pierna", "exercises": NEW_EXERCISES}

    result, writer = handle(SAVE_ROUTINE, arguments)

    assert writer.calls == []
    assert result.applied_change is None
    description = result.proposed_change
    for text in ("Pierna", "lunes", "Sentadilla", "Plancha", "4 series", "80 kg"):
        assert text in description
    assert "sin peso" in description
    assert payload(result)["estado"] == "pendiente_de_confirmacion"
    assert payload(result)["descripcion"] == description


def test_confirmed_save_routine_calls_writer():
    arguments = {"day": "lunes", "name": "Pierna", "exercises": NEW_EXERCISES}
    description = propose(SAVE_ROUTINE, arguments)

    result, writer = handle(
        SAVE_ROUTINE, arguments, confirmation=proposal_text(description)
    )

    assert writer.calls == [
        (
            "save_routine",
            (
                RoutineDetail(
                    "lunes",
                    "Pierna",
                    (
                        RoutineExercise("Sentadilla", 4, 6, 80),
                        RoutineExercise("Plancha", 3, 1, None),
                    ),
                ),
            ),
            {"replace": False},
        )
    ]
    assert result.applied_change == description
    assert result.proposed_change is None
    assert payload(result)["estado"] == "guardado"


@pytest.mark.parametrize(
    "answer",
    [
        "si",
        "Sí",
        "VALE",
        "ok.",
        "Confirmo",
        "adelante",
        "De acuerdo",
        "hazlo",
        "dale",
        "guárdalo",
        "guardala",
        "bórralo",
        "borrala",
        "elimínalo",
        "eliminala",
        "¡Sí, adelante!",
        "  sí   por favor ",
    ],
)
def test_confirmation_for_accepts_the_closed_list(answer):
    messages = [
        ChatMessage("user", "borra mi rutina"),
        ChatMessage("assistant", PROPOSAL),
        ChatMessage("user", answer),
    ]

    assert confirmation_for(messages) == PROPOSAL


def test_confirmations_are_normalized():
    assert all(c == c.lower() and c.isascii() for c in CONFIRMATIONS)
    assert len(CONFIRMATIONS) == len(set(CONFIRMATIONS))


@pytest.mark.parametrize(
    "answer",
    [
        "no",
        "No, déjalo",
        "sí, pero no",
        "sí no",
        "cancela",
        "quizá",
        "siempre",
        "okey",
        "vale pero no lo hagas",
        "",
    ],
)
def test_confirmation_for_rejects_everything_else(answer):
    messages = [ChatMessage("assistant", PROPOSAL), ChatMessage("user", answer)]

    assert confirmation_for(messages) is None


@pytest.mark.parametrize(
    "messages",
    [
        [],
        [ChatMessage("user", "sí")],
        [ChatMessage("user", "hola"), ChatMessage("user", "sí")],
        [ChatMessage("assistant", PROPOSAL)],
    ],
    ids=["vacio", "sin_asistente", "dos_de_usuario", "ultimo_asistente"],
)
def test_confirmation_for_needs_assistant_then_user(messages):
    assert confirmation_for(messages) is None


@pytest.mark.parametrize(
    "answer", ["no", "no, déjalo", "sí, pero no"], ids=["no", "no_dejalo", "si_pero_no"]
)
def test_rejection_never_writes(answer):
    routine = monday_routine()
    arguments = {"routine": "lunes", "exercise": "Fondos"}
    description = propose(DELETE_EXERCISE, arguments, routine)
    confirmation = confirmation_for(
        [ChatMessage("assistant", proposal_text(description)), ChatMessage("user", answer)]
    )

    result, writer = handle(
        DELETE_EXERCISE, arguments, routine, confirmation=confirmation
    )

    assert confirmation is None
    assert writer.calls == []
    assert result.applied_change is None
    assert result.proposed_change == description


def test_save_routine_on_taken_day_returns_error():
    arguments = {"day": "martes", "name": "Nueva", "exercises": NEW_EXERCISES}

    result, writer = handle(SAVE_ROUTINE, arguments, tuesday_routine("Espalda"))

    assert writer.calls == []
    assert result.proposed_change is None and result.applied_change is None
    assert set(payload(result)) == {"error"}
    assert "Espalda" in payload(result)["error"]
    assert "pregunta" in payload(result)["error"].lower()


def test_save_routine_on_taken_day_never_writes_even_if_confirmed():
    arguments = {"day": "martes", "name": "Nueva", "exercises": NEW_EXERCISES}
    confirmation = "Guardar la rutina «Nueva» del martes"

    result, writer = handle(
        SAVE_ROUTINE, arguments, tuesday_routine(), confirmation=confirmation
    )

    assert writer.calls == []
    assert set(payload(result)) == {"error"}


def test_edit_routine_to_a_taken_day_returns_error():
    arguments = {"routine": "lunes", "name": "Empuje", "day": "martes"}

    result, writer = handle(
        EDIT_ROUTINE, arguments, monday_routine(), tuesday_routine()
    )

    assert writer.calls == []
    assert result.proposed_change is None
    assert "Espalda" in payload(result)["error"]


def test_edit_routine_keeping_its_day_is_allowed():
    arguments = {"routine": "lunes", "name": "Nuevo", "day": "lunes"}

    result, _ = handle(EDIT_ROUTINE, arguments, monday_routine())

    assert result.proposed_change


def test_replace_describes_removed_routine():
    arguments = {
        "day": "martes",
        "name": "Nueva",
        "exercises": NEW_EXERCISES,
        "replace": True,
    }
    description = propose(SAVE_ROUTINE, arguments, tuesday_routine("Espalda"))

    result, writer = handle(
        SAVE_ROUTINE,
        arguments,
        tuesday_routine("Espalda"),
        confirmation=proposal_text(description),
    )

    assert "Espalda" in description
    assert "Remo" in description
    assert "Nueva" in description
    assert len(writer.calls) == 1
    name, (routine,), kwargs = writer.calls[0]
    assert (name, kwargs, routine.weekday, routine.name) == (
        "save_routine",
        {"replace": True},
        "martes",
        "Nueva",
    )
    assert result.applied_change == description


def test_replace_on_a_free_day_has_nothing_to_remove():
    arguments = {"day": "jueves", "name": "Nueva", "exercises": NEW_EXERCISES, "replace": True}

    description = propose(SAVE_ROUTINE, arguments, tuesday_routine())

    assert "Espalda" not in description


def test_ambiguous_routine_name_returns_candidates():
    routines = (
        monday_routine("Torso"),
        tuesday_routine("Torso"),
        RoutineDetail("jueves", "Pierna", ()),
    )

    result, writer = handle(DELETE_ROUTINE, {"routine": "torso"}, *routines)

    assert writer.calls == []
    assert result.proposed_change is None and result.applied_change is None
    error = payload(result)["error"]
    assert "lunes" in error and "martes" in error
    assert "Pierna" not in error


def test_ambiguous_exercise_name_returns_candidates():
    routine = RoutineDetail(
        "lunes",
        "Empuje",
        (
            RoutineExercise("Press banca", 4, 8, 60.0),
            RoutineExercise("Press militar", 3, 8, 30.0),
            RoutineExercise("Fondos", 3, 10, None),
        ),
    )

    result, writer = handle(
        DELETE_EXERCISE, {"routine": "lunes", "exercise": "press"}, routine
    )

    assert writer.calls == []
    assert result.proposed_change is None
    error = payload(result)["error"]
    assert "Press banca" in error and "Press militar" in error
    assert "Fondos" not in error


def test_duplicate_exercise_names_need_position():
    routine = RoutineDetail(
        "lunes",
        "Empuje",
        (
            RoutineExercise("Press banca", 4, 8, 60.0),
            RoutineExercise("Fondos", 3, 10, None),
            RoutineExercise("Press banca", 3, 10, 50.0),
        ),
    )

    result, writer = handle(
        DELETE_EXERCISE, {"routine": "lunes", "exercise": "Press banca"}, routine
    )

    assert writer.calls == []
    assert result.proposed_change is None
    assert "más de un ejercicio" in payload(result)["error"]


def test_position_disambiguates_duplicate_exercise_names():
    routine = RoutineDetail(
        "lunes",
        "Empuje",
        (
            RoutineExercise("Press banca", 4, 8, 60.0),
            RoutineExercise("Fondos", 3, 10, None),
            RoutineExercise("Press banca", 3, 10, 50.0),
        ),
    )

    description = propose(
        DELETE_EXERCISE,
        {"routine": "lunes", "exercise": "Press banca", "position": 3},
        routine,
    )

    assert "50" in description
    result, writer = handle(
        DELETE_EXERCISE,
        {"routine": "lunes", "exercise": "Press banca", "position": 3},
        routine,
        confirmation=proposal_text(description),
    )

    assert writer.calls == [("delete_exercise", ("lunes", 3), {})]
    assert result.applied_change is not None


def test_exact_exercise_name_wins_over_partial_matches():
    routine = RoutineDetail(
        "lunes",
        "Empuje",
        (
            RoutineExercise("Press", 3, 8, None),
            RoutineExercise("Press militar", 3, 8, None),
        ),
    )

    result, _ = handle(
        DELETE_EXERCISE, {"routine": "lunes", "exercise": "PRESS"}, routine
    )

    assert result.proposed_change
    assert "Press militar" not in result.proposed_change.split("ejercicio")[-1]


@pytest.mark.parametrize(
    "name, arguments, expected",
    [
        (DELETE_ROUTINE, {"routine": "viernes"}, ["Empuje", "Espalda"]),
        (DELETE_ROUTINE, {"routine": "Inexistente"}, ["Empuje", "Espalda"]),
        (
            EDIT_ROUTINE,
            {"routine": "Inexistente", "name": "x", "day": "jueves"},
            ["Empuje"],
        ),
        (
            DELETE_EXERCISE,
            {"routine": "lunes", "exercise": "Dominadas"},
            ["Press banca", "Fondos", "Press militar"],
        ),
        (
            EDIT_EXERCISE,
            {
                "routine": "lunes",
                "exercise": "Dominadas",
                "name": "x",
                "sets": 1,
                "reps": 1,
            },
            ["Press banca", "Fondos"],
        ),
        (
            SAVE_EXERCISE,
            {"routine": "viernes", "name": "x", "sets": 1, "reps": 1},
            ["Empuje", "Espalda"],
        ),
    ],
    ids=[
        "dia_sin_rutina",
        "nombre_inexistente",
        "editar_rutina",
        "ejercicio_inexistente",
        "editar_ejercicio",
        "guardar_ejercicio",
    ],
)
def test_missing_routine_or_exercise_returns_error(name, arguments, expected):
    result, writer = handle(name, arguments, monday_routine(), tuesday_routine())

    assert writer.calls == []
    assert result.proposed_change is None and result.applied_change is None
    assert set(payload(result)) == {"error"}
    for text in expected:
        assert text in payload(result)["error"]
    assert "inexistente" not in payload(result)["error"].lower()
    assert "Dominadas" not in payload(result)["error"]


def test_missing_routine_with_no_saved_routines_says_none():
    result, _ = handle(DELETE_ROUTINE, {"routine": "lunes"})

    assert "ninguna" in payload(result)["error"]


def test_confirmation_without_matching_proposal_only_proposes():
    arguments = {"routine": "lunes", "exercise": "Fondos"}

    result, writer = handle(
        DELETE_EXERCISE,
        arguments,
        monday_routine(),
        confirmation="Te propongo cambiar la rutina del martes por otra",
    )

    assert writer.calls == []
    assert result.applied_change is None
    assert result.proposed_change


def test_changed_arguments_after_confirmation_are_a_new_proposal():
    original = {"routine": "lunes", "exercise": "Fondos"}
    description = propose(DELETE_EXERCISE, original, monday_routine())

    result, writer = handle(
        DELETE_EXERCISE,
        {"routine": "lunes", "exercise": "Press banca"},
        monday_routine(),
        confirmation=proposal_text(description),
    )

    assert writer.calls == []
    assert result.proposed_change and result.proposed_change != description


def test_today_changing_between_requests_reproposes():
    arguments = {"day": "hoy", "name": "Pierna", "exercises": NEW_EXERCISES}
    description = propose(SAVE_ROUTINE, arguments, today=MONDAY)

    result, writer = handle(
        SAVE_ROUTINE,
        arguments,
        confirmation=proposal_text(description),
        today=date(2026, 12, 15),
    )

    assert "martes" in result.proposed_change
    assert writer.calls == []


def test_today_resolves_to_the_server_weekday():
    arguments = {"day": "hoy", "name": "Pierna", "exercises": NEW_EXERCISES}

    description = propose(SAVE_ROUTINE, arguments, today=date(2026, 12, 16))

    assert "miércoles" in description


def test_routine_named_like_a_weekday_is_read_as_the_day():
    routines = (monday_routine("martes"), tuesday_routine("Espalda"))

    result, _ = handle(DELETE_ROUTINE, {"routine": "martes"}, *routines)

    assert "Espalda" in result.proposed_change


def test_routine_is_found_by_today_and_by_name_ignoring_case_and_accents():
    by_today, _ = handle(DELETE_ROUTINE, {"routine": "hoy"}, monday_routine())
    by_name, _ = handle(
        DELETE_ROUTINE, {"routine": "EMPUJÉ"}, monday_routine("empuje")
    )

    assert by_today.proposed_change
    assert by_name.proposed_change


CASES = {
    SAVE_ROUTINE: (
        {"day": "jueves", "name": "Pierna", "exercises": NEW_EXERCISES},
        [],
        ["Pierna", "Sentadilla", "Plancha", "jueves"],
        (
            "save_routine",
            (
                RoutineDetail(
                    "jueves",
                    "Pierna",
                    (
                        RoutineExercise("Sentadilla", 4, 6, 80),
                        RoutineExercise("Plancha", 3, 1, None),
                    ),
                ),
            ),
            {"replace": False},
        ),
    ),
    EDIT_ROUTINE: (
        {"routine": "lunes", "name": "Torso", "day": "miércoles"},
        [monday_routine()],
        ["Antes", "Después", "Empuje", "Torso", "lunes", "miércoles"],
        ("edit_routine", ("lunes",), {"name": "Torso", "new_weekday": "miercoles"}),
    ),
    DELETE_ROUTINE: (
        {"routine": "Empuje"},
        [monday_routine()],
        ["Empuje", "Press banca", "Fondos", "Press militar", "lunes"],
        ("delete_routine", ("lunes",), {}),
    ),
    SAVE_EXERCISE: (
        {"routine": "lunes", "name": "Curl", "sets": 3, "reps": 12, "weight_kg": 15.5},
        [monday_routine()],
        ["Curl", "3 series", "12 repeticiones", "15.5 kg", "Empuje"],
        ("save_exercise", ("lunes", RoutineExercise("Curl", 3, 12, 15.5)), {}),
    ),
    EDIT_EXERCISE: (
        {
            "routine": "lunes",
            "exercise": "fondos",
            "name": "Fondos lastrados",
            "sets": 4,
            "reps": 8,
            "weight_kg": 10,
        },
        [monday_routine()],
        ["Antes", "Después", "Fondos", "Fondos lastrados", "sin peso", "10 kg"],
        (
            "edit_exercise",
            ("lunes", 2, RoutineExercise("Fondos lastrados", 4, 8, 10)),
            {},
        ),
    ),
    DELETE_EXERCISE: (
        {"routine": "lunes", "exercise": "Press militar"},
        [monday_routine()],
        ["Press militar", "3 series", "32.5 kg", "Empuje"],
        ("delete_exercise", ("lunes", 3), {}),
    ),
}


def test_every_write_tool_has_a_case():
    assert set(CASES) == set(WRITE_TOOLS)


@pytest.mark.parametrize("name", list(CASES))
def test_each_operation_describes_and_applies(name):
    arguments, routines, texts, expected_call = CASES[name]

    proposed, writer = handle(name, arguments, *routines)

    assert writer.calls == []
    description = proposed.proposed_change
    for text in texts:
        assert text in description
    confirmed, writer = handle(
        name, arguments, *routines, confirmation=proposal_text(description)
    )

    assert writer.calls == [expected_call]
    assert confirmed.applied_change == description
    assert payload(confirmed)["estado"] == "guardado"


def test_weight_is_shown_without_decimal_when_whole():
    arguments = {"routine": "lunes", "name": "Curl", "sets": 3, "reps": 12, "weight_kg": 20.0}

    description = propose(SAVE_EXERCISE, arguments, monday_routine())

    assert "20 kg" in description
    assert "20.0" not in description


def test_description_is_deterministic():
    arguments = CASES[EDIT_EXERCISE][0]

    assert propose(EDIT_EXERCISE, arguments, monday_routine()) == propose(
        EDIT_EXERCISE, arguments, monday_routine()
    )


@pytest.mark.parametrize(
    "name, arguments",
    [
        (SAVE_ROUTINE, "texto"),
        (SAVE_ROUTINE, None),
        (SAVE_ROUTINE, {}),
        (SAVE_ROUTINE, {"day": SECRET_VALUE, "name": "x", "exercises": NEW_EXERCISES}),
        (SAVE_ROUTINE, {"day": ["lunes"], "name": "x", "exercises": NEW_EXERCISES}),
        (SAVE_ROUTINE, {"day": "lunes", "name": "", "exercises": NEW_EXERCISES}),
        (SAVE_ROUTINE, {"day": "lunes", "name": "   ", "exercises": NEW_EXERCISES}),
        (SAVE_ROUTINE, {"day": "lunes", "name": SECRET_VALUE * 10, "exercises": NEW_EXERCISES}),
        (SAVE_ROUTINE, {"day": "lunes", "name": 5, "exercises": NEW_EXERCISES}),
        (SAVE_ROUTINE, {"day": "lunes", "name": "x"}),
        (SAVE_ROUTINE, {"day": "lunes", "name": "x", "exercises": []}),
        (SAVE_ROUTINE, {"day": "lunes", "name": "x", "exercises": SECRET_VALUE}),
        (SAVE_ROUTINE, {"day": "lunes", "name": "x", "exercises": [SECRET_VALUE]}),
        (
            SAVE_ROUTINE,
            {
                "day": "lunes",
                "name": "x",
                "exercises": [{"name": "e", "sets": 1, "reps": 1}] * 21,
            },
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": NEW_EXERCISES, "replace": SECRET_VALUE},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 0, "reps": 1}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1, "reps": -1}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1.5, "reps": 1}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": True, "reps": 1}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": "3", "reps": 1}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1, "reps": 1, "weight_kg": -1}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1, "reps": 1, "weight_kg": SECRET_VALUE}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1, "reps": 1, "weight_kg": True}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1, "reps": 1, "weight_kg": float("nan")}]},
        ),
        (
            SAVE_ROUTINE,
            {"day": "lunes", "name": "x", "exercises": [{"name": "e", "sets": 1, "reps": 1, "weight_kg": float("inf")}]},
        ),
        (EDIT_ROUTINE, {"routine": "lunes", "name": "x"}),
        (EDIT_ROUTINE, {"routine": "lunes", "name": "x", "day": SECRET_VALUE}),
        (EDIT_ROUTINE, {"routine": ["lunes"], "name": "x", "day": "lunes"}),
        (DELETE_ROUTINE, {}),
        (DELETE_ROUTINE, {"routine": ""}),
        (DELETE_ROUTINE, {"routine": SECRET_VALUE * 10}),
        (SAVE_EXERCISE, {"routine": "lunes", "name": "x", "sets": 1}),
        (SAVE_EXERCISE, {"routine": "lunes", "name": "x", "sets": 1, "reps": SECRET_VALUE}),
        (EDIT_EXERCISE, {"routine": "lunes", "name": "x", "sets": 1, "reps": 1}),
        (EDIT_EXERCISE, {"routine": "lunes", "exercise": 3, "name": "x", "sets": 1, "reps": 1}),
        (DELETE_EXERCISE, {"routine": "lunes"}),
        (DELETE_EXERCISE, {"routine": "lunes", "exercise": [SECRET_VALUE]}),
        ("borrar-" + SECRET_VALUE, {}),
    ],
)
def test_invalid_arguments_return_error_without_values(name, arguments):
    result, writer = handle(name, arguments, monday_routine(), tuesday_routine())

    assert writer.calls == []
    assert result.proposed_change is None and result.applied_change is None
    assert set(payload(result)) == {"error"}
    assert payload(result)["error"].strip()
    assert SECRET_VALUE not in result.content
    assert not result.avoids_joints


def test_invalid_arguments_never_write_even_if_confirmed():
    result, writer = handle(
        SAVE_ROUTINE,
        {"day": "lunes", "name": "x", "exercises": []},
        confirmation="Guardar la rutina «x» del lunes",
    )

    assert writer.calls == []
    assert set(payload(result)) == {"error"}


def test_boundary_values_are_valid():
    exercises = [{"name": "e" * 100, "sets": 1, "reps": 1, "weight_kg": 0}] * 20
    arguments = {"day": "lunes", "name": "n" * 100, "exercises": exercises}

    result, _ = handle(SAVE_ROUTINE, arguments)

    assert result.proposed_change


def test_one_hundred_and_one_characters_is_too_long():
    arguments = {"day": "lunes", "name": "n" * 101, "exercises": NEW_EXERCISES}

    result, _ = handle(SAVE_ROUTINE, arguments)

    assert set(payload(result)) == {"error"}


def test_store_errors_become_results_and_nothing_is_saved():
    arguments = {"routine": "lunes", "exercise": "Fondos"}
    description = propose(DELETE_EXERCISE, arguments, monday_routine())
    errors = [
        RoutineDayTakenError("lunes"),
        RoutineNotFoundError("lunes"),
        ExerciseNotFoundError("lunes", 2),
    ]

    for error in errors:
        result, writer = handle(
            DELETE_EXERCISE,
            arguments,
            monday_routine(),
            writer=FakeWriter(error),
            confirmation=proposal_text(description),
        )

        assert len(writer.calls) == 1
        assert result.applied_change is None and result.proposed_change is None
        assert set(payload(result)) == {"error"}
        assert "No se ha guardado nada" in payload(result)["error"]


def test_other_store_errors_are_not_swallowed():
    arguments = {"routine": "lunes", "exercise": "Fondos"}
    description = propose(DELETE_EXERCISE, arguments, monday_routine())

    with pytest.raises(RuntimeError):
        handle(
            DELETE_EXERCISE,
            arguments,
            monday_routine(),
            writer=FakeWriter(RuntimeError("base bloqueada")),
            confirmation=proposal_text(description),
        )


def test_results_carry_no_internal_identifiers():
    arguments = CASES[EDIT_EXERCISE][0]
    description = propose(EDIT_EXERCISE, arguments, monday_routine())

    result, _ = handle(
        EDIT_EXERCISE, arguments, monday_routine(), confirmation=proposal_text(description)
    )

    assert set(payload(result)) == {"estado", "descripcion"}
    assert "id" not in payload(result)


def test_applied_change_is_logged_without_values(caplog):
    arguments = {
        "routine": "lunes",
        "exercise": "Fondos",
        "name": SECRET_VALUE,
        "sets": 7,
        "reps": 9,
        "weight_kg": 123,
    }
    description = propose(EDIT_EXERCISE, arguments, monday_routine())

    with caplog.at_level(logging.DEBUG):
        handle(
            EDIT_EXERCISE,
            arguments,
            monday_routine(),
            confirmation=proposal_text(description),
        )

    records = [r for r in caplog.records if r.name.startswith("app.services")]
    assert len(records) == 1
    assert EDIT_EXERCISE in records[0].getMessage()
    for text in (SECRET_VALUE, "lunes", "Fondos", "Empuje", "123", "7", "9"):
        assert text not in records[0].getMessage().replace(EDIT_EXERCISE, "")


def test_proposals_and_failures_are_not_logged(caplog):
    with caplog.at_level(logging.DEBUG):
        handle(DELETE_ROUTINE, {"routine": "lunes"}, monday_routine())
        handle(DELETE_ROUTINE, {"routine": SECRET_VALUE}, monday_routine())

    assert caplog.records == []


def test_rejected_write_result_is_an_error_without_change():
    result = rejected_write_result()

    assert set(payload(result)) == {"error"}
    assert result.proposed_change is None and result.applied_change is None


def test_truncated_routine_after_confirmation_is_a_new_proposal():
    full = {"day": "lunes", "name": "Pierna", "exercises": NEW_EXERCISES}
    truncated = {"day": "lunes", "name": "Pierna", "exercises": NEW_EXERCISES[:1]}
    description = propose(SAVE_ROUTINE, full)

    result, writer = handle(
        SAVE_ROUTINE, truncated, confirmation=proposal_text(description)
    )

    assert writer.calls == []
    assert result.applied_change is None
    assert result.proposed_change
    assert result.proposed_change != description
    assert "Plancha" not in result.proposed_change
    assert payload(result)["estado"] == "pendiente_de_confirmacion"


def test_saved_notice_is_not_a_confirmation_of_the_change():
    arguments = {"routine": "lunes", "exercise": "Fondos"}
    description = propose(DELETE_EXERCISE, arguments, monday_routine())

    result, writer = handle(
        DELETE_EXERCISE,
        arguments,
        monday_routine(),
        confirmation=f"Cambio guardado:\n{description}",
    )

    assert writer.calls == []
    assert result.proposed_change == description


@pytest.mark.parametrize(
    "previous",
    [
        "¿Quieres que borre la rutina del lunes?",
        "Cambio guardado:\nSe ha eliminado la rutina del lunes.",
        "Te propongo borrar la rutina del lunes. ¿Sí?",
    ],
    ids=["pregunta_del_modelo", "aviso_de_guardado", "texto_sin_prefijo"],
)
def test_confirmation_for_needs_a_previous_proposal(previous):
    messages = [ChatMessage("assistant", previous), ChatMessage("user", "sí")]

    assert confirmation_for(messages) is None


def test_confirmation_for_needs_the_exact_proposal_prefix():
    previous = f"Hola.\n{PROPOSAL_PREFIX.upper()}\nBorrar la rutina."
    messages = [ChatMessage("assistant", previous), ChatMessage("user", "sí")]

    assert confirmation_for(messages) is None


def test_confirmation_for_ignores_spacing_in_the_proposal_prefix():
    spaced = PROPOSAL_PREFIX.replace(" ", "  \n ")
    previous = f"Hola.\n  {spaced}\nBorrar la rutina.  "
    messages = [ChatMessage("assistant", previous), ChatMessage("user", "sí")]

    assert confirmation_for(messages) == previous


@pytest.mark.parametrize("answer", ["SÍ", "Sí.", "¡Sí!"])
def test_user_confirmation_stays_normalized(answer):
    messages = [ChatMessage("assistant", PROPOSAL), ChatMessage("user", answer)]

    assert confirmation_for(messages) == PROPOSAL


@pytest.mark.parametrize(
    "answer",
    ["Si la borro, ¿puedo recuperarla después?", "¿sí?", "sí?", "vale ¿seguro?"],
)
def test_question_is_not_a_confirmation(answer):
    messages = [ChatMessage("assistant", PROPOSAL), ChatMessage("user", answer)]

    assert confirmation_for(messages) is None


@pytest.mark.parametrize("answer", ["Sí.", "¡Sí!"])
def test_exclamation_and_period_still_confirm(answer):
    messages = [ChatMessage("assistant", PROPOSAL), ChatMessage("user", answer)]

    assert confirmation_for(messages) == PROPOSAL


def test_proposal_text_wraps_the_description():
    text = proposal_text("Borrar X")

    assert text.startswith(PROPOSAL_PREFIX)
    assert "\nBorrar X\n" in text


PIERNA = {"day": "lunes", "name": "Pierna", "exercises": NEW_EXERCISES}


@pytest.mark.parametrize(
    "name",
    ["PIERNA", "Piérna", "Pierna 💪"],
    ids=["mayusculas", "tilde_anadida", "emoji_anadido"],
)
def test_confirmation_needs_the_exact_proposal_text(name):
    description = propose(SAVE_ROUTINE, PIERNA)

    result, writer = handle(
        SAVE_ROUTINE,
        {**PIERNA, "name": name},
        confirmation=proposal_text(description),
    )

    assert writer.calls == []
    assert result.applied_change is None
    assert result.proposed_change
    assert name in result.proposed_change
    assert payload(result)["estado"] == "pendiente_de_confirmacion"


def test_confirmation_ignores_spacing_of_the_proposal():
    description = propose(SAVE_ROUTINE, PIERNA)
    respaced = "  " + proposal_text(description).replace(" ", "  ").replace(
        "\n", " \n\n "
    )

    result, writer = handle(SAVE_ROUTINE, PIERNA, confirmation=respaced)

    assert len(writer.calls) == 1
    assert result.applied_change == description


def test_merged_exercises_after_confirmation_are_a_new_proposal():
    description = propose(SAVE_ROUTINE, PIERNA)
    merged = {
        **PIERNA,
        "exercises": [
            {"name": "Sentadilla Plancha", "sets": 4, "reps": 6, "weight_kg": 80}
        ],
    }

    result, writer = handle(
        SAVE_ROUTINE, merged, confirmation=proposal_text(description)
    )

    assert writer.calls == []
    assert result.applied_change is None
    assert result.proposed_change and result.proposed_change != description


def test_save_exercise_description_names_the_new_position():
    arguments = {"routine": "lunes", "name": "Curl", "sets": 3, "reps": 12, "weight_kg": 15}
    routine = monday_routine()
    longer = RoutineDetail(
        "lunes", "Empuje", (*routine.exercises, RoutineExercise("Curl", 3, 12, 15))
    )

    first = propose(SAVE_EXERCISE, arguments, routine)
    second = propose(SAVE_EXERCISE, arguments, longer)

    assert "ejercicio 4 de la rutina" in first
    assert "ejercicio 5 de la rutina" in second
    # CB-02: la posición cambió y la confirmación ya no coincide.
    result, writer = handle(
        SAVE_EXERCISE, arguments, longer, confirmation=proposal_text(first)
    )
    assert writer.calls == []
    assert result.proposed_change == second
