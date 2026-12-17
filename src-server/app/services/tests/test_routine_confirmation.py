from datetime import date

import pytest

from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.routine_changes.apply import handle_change
from app.services.routine_changes.confirmation import (
    CONFIRMATIONS,
    PROPOSAL_PREFIX,
    confirmation_for,
    proposal_text,
)
from app.services.routine_changes.tool_names import DELETE_EXERCISE

MONDAY = date(2026, 12, 14)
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


def handle(name, arguments, *routines, writer=None, confirmation=None, today=MONDAY):
    writer = writer if writer is not None else FakeWriter()
    result = handle_change(
        FakeReader(*routines), writer, ToolCall(name, arguments), today, confirmation
    )
    return result, writer


def propose(name, arguments, *routines, today=MONDAY):
    result, writer = handle(name, arguments, *routines, today=today)
    assert result.proposed_change
    assert writer.calls == []
    return result.proposed_change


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
