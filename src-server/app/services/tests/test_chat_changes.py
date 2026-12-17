import json

import pytest

from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.services.chat.notices import ASK_AGAIN, NOTHING_SAVED
from app.services.chat.prompts import SYSTEM_PROMPT
from app.services.chat.reply import reply_to_chat
from app.services.chat_tools.definitions import (
    GET_CATALOG_EXERCISES,
    GET_ROUTINE_FOR_DAY,
)
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.model.errors import ModelUnavailableError
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes import confirmation
from app.services.routine_changes.confirmation import APPLIED_PREFIX, PROPOSAL_PREFIX
from app.services.routine_changes.tool_names import (
    DELETE_EXERCISE,
    SAVE_EXERCISE,
    SAVE_ROUTINE,
    WRITE_TOOLS,
)
from app.services.tests.conftest import TODAY, FakeChatModel


def ask(model, reader, writer, text="hola"):
    return reply_to_chat(model, reader, writer, [ChatMessage("user", text)], TODAY, PendingChanges())


def catalog_call(**arguments):
    return ToolCall(GET_CATALOG_EXERCISES, arguments)


def routine_call(day="hoy"):
    return ToolCall(GET_ROUTINE_FOR_DAY, {"day": day})


EXERCISES = [{"name": "Press banca", "sets": 4, "reps": 8, "weight_kg": 60}]


def save_call(day="lunes", name="Empuje", **extra):
    return ToolCall(
        SAVE_ROUTINE, {"day": day, "name": name, "exercises": EXERCISES, **extra}
    )


def delete_exercise_call(exercise="Press banca"):
    return ToolCall(DELETE_EXERCISE, {"routine": "lunes", "exercise": exercise})


def tool_results(model):
    return [m for m in model.calls[1] if m.role == "tool"]


def proposed_description(reader, writer, call):
    """Descripción que el servidor propone para una llamada, sin escribir."""
    model = FakeChatModel(ModelReply("", (call,)), ModelReply("texto"))
    reply = ask(model, reader, writer)
    return reply.content.split(f"{PROPOSAL_PREFIX}\n", 1)[1].rsplit("\n", 1)[0]


def confirm(description):
    return [
        ChatMessage("user", "guarda la rutina"),
        ChatMessage("assistant", confirmation.proposal_text(description)),
        ChatMessage("user", "sí"),
    ]


def propose(reader, writer, pending, call):
    """Primer turno: el modelo llama a la función y el servidor propone."""
    model = FakeChatModel(ModelReply("", (call,)), ModelReply("Revísalo."))
    request = ChatMessage("user", "guárdala")
    reply = reply_to_chat(model, reader, writer, [request], TODAY, pending)
    return [request, reply]


def test_pending_change_appends_proposal(reader, writer):
    model = FakeChatModel(
        ModelReply("", (save_call(),)), ModelReply("Te la preparo.")
    )

    reply = ask(model, reader, writer, "rutina para el lunes con series y peso")

    assert reply.content.startswith("Te la preparo.\n\n")
    assert PROPOSAL_PREFIX in reply.content
    for text in ("Empuje", "lunes", "Press banca", "4 series", "60 kg"):
        assert text in reply.content
    assert "sí" in reply.content.lower() and "no" in reply.content.lower()
    assert APPLIED_PREFIX not in reply.content
    assert NOTHING_SAVED not in reply.content
    assert reader.get_routine_for_weekday("lunes") is None
    [result] = tool_results(model)
    assert json.loads(result.content)["estado"] == "pendiente_de_confirmacion"


def test_applied_change_appends_saved_notice(reader, writer):
    description = proposed_description(reader, writer, save_call())
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply("Hecho."))

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reply.content == f"Hecho.\n\n{APPLIED_PREFIX}\n{description}"
    assert PROPOSAL_PREFIX not in reply.content
    assert NOTHING_SAVED not in reply.content
    saved = reader.get_routine_for_weekday("lunes")
    assert saved.name == "Empuje"
    assert [e.name for e in saved.exercises] == ["Press banca"]


def test_confirmation_without_write_appends_nothing_saved(reader, writer):
    description = proposed_description(reader, writer, save_call())
    model = FakeChatModel(ModelReply("Perfecto, ya está."))

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reply.content == ASK_AGAIN
    assert reader.get_routine_for_weekday("lunes") is None


def test_confirmation_with_read_call_only_says_nothing_saved(reader, writer):
    description = proposed_description(reader, writer, save_call())
    model = FakeChatModel(ModelReply("", (routine_call(),)), ModelReply("Mira."))

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reply.content == ASK_AGAIN


def test_message_that_is_not_a_confirmation_never_says_nothing_saved(
    reader, writer
):
    description = proposed_description(reader, writer, save_call())
    history = confirm(description)[:-1] + [ChatMessage("user", "no")]
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply("Vale."))

    reply = reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    assert NOTHING_SAVED not in reply.content
    assert PROPOSAL_PREFIX in reply.content
    assert reader.get_routine_for_weekday("lunes") is None


def test_rejection_does_not_delete_the_exercise(reader, writer, database_path):
    writer.save_routine(
        RoutineDetail("lunes", "Empuje", (RoutineExercise("Press banca", 4, 8, 60),)),
        replace=False,
    )
    description = proposed_description(reader, writer, delete_exercise_call())
    history = confirm(description)[:-1] + [ChatMessage("user", "no")]
    model = FakeChatModel(
        ModelReply("", (delete_exercise_call(),)), ModelReply("Entendido.")
    )

    reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    assert len(reader.get_routine_for_weekday("lunes").exercises) == 1


def test_confirmation_for_another_change_is_proposed_not_written(reader, writer):
    description = proposed_description(reader, writer, save_call(name="Empuje"))
    model = FakeChatModel(
        ModelReply("", (save_call(name="Otra"),)), ModelReply("Hecho.")
    )

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reader.get_routine_for_weekday("lunes") is None
    assert PROPOSAL_PREFIX in reply.content and "Otra" in reply.content
    assert NOTHING_SAVED in reply.content


def test_second_write_call_returns_error(reader, writer):
    calls = (save_call(day="lunes"), save_call(day="martes", name="Otra"))
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply = ask(model, reader, writer)

    first, second = tool_results(model)
    assert json.loads(first.content)["estado"] == "pendiente_de_confirmacion"
    assert set(json.loads(second.content)) == {"error"}
    assert "Otra" not in reply.content and "martes" not in reply.content
    assert reply.content.count(PROPOSAL_PREFIX) == 1


def test_second_write_call_is_not_written_after_confirmation(reader, writer):
    description = proposed_description(reader, writer, save_call(day="lunes"))
    calls = (save_call(day="lunes"), save_call(day="martes", name="Otra"))
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reader.get_routine_for_weekday("lunes") is not None
    assert reader.get_routine_for_weekday("martes") is None


def test_read_calls_do_not_count_as_the_write_of_the_message(reader, writer):
    calls = (routine_call(), save_call(), catalog_call(muscle_group="pecho"))
    model = FakeChatModel(ModelReply("", calls), ModelReply("final"))

    reply = ask(model, reader, writer)

    results = [json.loads(m.content) for m in tool_results(model)]
    assert "error" not in results[0] and "error" not in results[2]
    assert results[1]["estado"] == "pendiente_de_confirmacion"
    assert PROPOSAL_PREFIX in reply.content


def test_store_error_after_confirmation_says_nothing_saved(reader, writer):
    description = proposed_description(reader, writer, save_call())
    # El día se ocupa entre la propuesta y la confirmación.
    writer.save_routine(RoutineDetail("lunes", "Otra", ()), replace=False)
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply("final"))

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert NOTHING_SAVED in reply.content
    assert APPLIED_PREFIX not in reply.content
    assert reader.get_routine_for_weekday("lunes").name == "Otra"


def test_model_copying_the_description_is_not_repeated(reader, writer):
    description = proposed_description(reader, writer, save_call())
    copied = f"{PROPOSAL_PREFIX}\n{description}\nResponde sí para confirmarlo o no para cancelarlo."
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply(copied))

    reply = ask(model, reader, writer)

    assert reply.content == copied
    assert reply.content.count(description) == 1


def test_model_copying_the_saved_notice_is_not_repeated(reader, writer):
    description = proposed_description(reader, writer, save_call())
    copied = f"Listo.\n\n{APPLIED_PREFIX}\n{description}"
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply(copied))

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reply.content == copied


def test_nothing_saved_notice_is_not_repeated_if_copied(reader, writer):
    description = proposed_description(reader, writer, save_call())
    model = FakeChatModel(ModelReply(f"Ok. {NOTHING_SAVED}"))

    reply = reply_to_chat(model, reader, writer, confirm(description), TODAY, PendingChanges())

    assert reply.content.count(NOTHING_SAVED) == 1


def test_system_prompt_allows_confirmed_changes(reader, writer):
    model = FakeChatModel()

    ask(model, reader, writer)

    prompt = SYSTEM_PROMPT.lower()
    assert "no puedes crear" not in prompt
    assert "ni eliminar" not in prompt
    assert "solo lectura" not in prompt
    assert "confirmación" in prompt
    assert "mismos argumentos" in prompt
    assert "dolor" in prompt and "nombres" in prompt
    assert {tool.name for tool in model.tools[0]} == {
        GET_ROUTINE_FOR_DAY,
        GET_CATALOG_EXERCISES,
        *WRITE_TOOLS,
    }
    assert len(model.tools[0]) == 8


def test_system_prompt_covers_routine_interview(reader, writer):
    model = FakeChatModel()

    ask(model, reader, writer)

    prompt = SYSTEM_PROMPT.lower()
    for phrase in ("objetivo", "material", "nivel", "grupo muscular", "entrevista"):
        assert phrase in prompt
    assert "cerrada" in prompt or "catálogo" in prompt
    assert "funciones de escritura" in prompt


def test_system_prompt_covers_daily_adaptation_without_write(reader, writer):
    model = FakeChatModel()

    ask(model, reader, writer)

    prompt = SYSTEM_PROMPT.lower()
    for phrase in ("cansado", "agotado", "más suave", "hoy"):
        assert phrase in prompt
    assert "no modifica la rutina guardada" in prompt
    assert "ni llama a funciones de escritura" in prompt


def test_system_prompt_covers_permanent_adaptation_and_privacy(reader, writer):
    model = FakeChatModel()

    ask(model, reader, writer)

    prompt = SYSTEM_PROMPT.lower()
    assert "fijo" in prompt or "semanal" in prompt
    assert "confirmación" in prompt
    assert "argumentos" in prompt
    assert "estado físico" in prompt or "sensaciones" in prompt


def test_confirmation_to_saved_notice_does_not_write_again(reader, writer):
    description = proposed_description(reader, writer, save_call())
    history = [
        ChatMessage("user", "guarda la rutina"),
        ChatMessage("assistant", f"{APPLIED_PREFIX}\n{description}"),
        ChatMessage("user", "vale, gracias"),
    ]
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply("De nada."))

    reply = reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    assert reader.get_routine_for_weekday("lunes") is None
    assert PROPOSAL_PREFIX in reply.content and description in reply.content
    assert NOTHING_SAVED not in reply.content
    assert APPLIED_PREFIX not in reply.content


def test_confirmation_to_saved_notice_keeps_a_single_exercise(reader, writer):
    writer.save_routine(
        RoutineDetail("lunes", "Empuje", (RoutineExercise("Press banca", 4, 8, 60),)),
        replace=False,
    )
    call = ToolCall(
        SAVE_EXERCISE,
        {"routine": "lunes", "name": "Fondos", "sets": 3, "reps": 10, "weight_kg": 0},
    )
    description = proposed_description(reader, writer, call)
    writer_model = FakeChatModel(ModelReply("", (call,)), ModelReply("Hecho."))
    reply_to_chat(
        writer_model, reader, writer, confirm(description), TODAY, PendingChanges()
    )
    history = [
        ChatMessage("user", "añade fondos"),
        ChatMessage("assistant", f"{APPLIED_PREFIX}\n{description}"),
        ChatMessage("user", "vale, gracias"),
    ]
    model = FakeChatModel(ModelReply("", (call,)), ModelReply("De nada."))

    reply = reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    names = [e.name for e in reader.get_routine_for_weekday("lunes").exercises]
    assert names.count("Fondos") == 1
    assert NOTHING_SAVED not in reply.content


@pytest.mark.parametrize(
    "previous",
    ["¿Quieres que guarde la rutina?", f"{APPLIED_PREFIX}\nSe ha guardado algo."],
    ids=["pregunta_del_modelo", "aviso_de_guardado"],
)
def test_confirmation_without_proposal_never_says_nothing_saved(
    reader, writer, previous
):
    history = [
        ChatMessage("user", "hola"),
        ChatMessage("assistant", previous),
        ChatMessage("user", "sí"),
    ]
    model = FakeChatModel(ModelReply("Entendido."))

    reply = reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    assert reply.content == "Entendido."
    assert NOTHING_SAVED not in reply.content


def test_question_after_delete_proposal_does_not_delete(reader, writer):
    writer.save_routine(
        RoutineDetail("lunes", "Empuje", (RoutineExercise("Press banca", 4, 8, 60),)),
        replace=False,
    )
    description = proposed_description(reader, writer, delete_exercise_call())
    history = confirm(description)[:-1] + [
        ChatMessage("user", "Si lo borro, ¿puedo recuperarlo después?")
    ]
    model = FakeChatModel(
        ModelReply("", (delete_exercise_call(),)), ModelReply("Sí se puede.")
    )

    reply = reply_to_chat(model, reader, writer, history, TODAY, PendingChanges())

    assert len(reader.get_routine_for_weekday("lunes").exercises) == 1
    assert NOTHING_SAVED not in reply.content
    assert PROPOSAL_PREFIX in reply.content


def test_model_copy_with_other_spacing_is_not_repeated(reader, writer):
    description = proposed_description(reader, writer, save_call())
    copied = confirmation.proposal_text(description).replace(" ", "  ").replace(
        "\n", " \n\n"
    )
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply(copied))

    reply = ask(model, reader, writer)

    assert reply.content == copied
    assert " ".join(reply.content.split()).count("Press banca") == 1

    history = [
        ChatMessage("user", "guarda la rutina"),
        ChatMessage("assistant", reply.content),
        ChatMessage("user", "sí"),
    ]
    confirm_model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply("Hecho."))

    confirmed = reply_to_chat(confirm_model, reader, writer, history, TODAY, PendingChanges())

    assert reader.get_routine_for_weekday("lunes").name == "Empuje"
    assert APPLIED_PREFIX in confirmed.content


def test_model_copy_with_other_case_gets_the_server_proposal(reader, writer):
    description = proposed_description(reader, writer, save_call())
    copied = confirmation.proposal_text(description.replace("Empuje", "EMPUJE"))
    copied = copied.replace("Press banca", "PRESS BANCA").lower()
    model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply(copied))

    reply = ask(model, reader, writer)

    assert reply.content.startswith(copied)
    assert confirmation.proposal_text(description) in reply.content
    assert reader.get_routine_for_weekday("lunes") is None

    history = [
        ChatMessage("user", "guarda la rutina"),
        ChatMessage("assistant", reply.content),
        ChatMessage("user", "sí"),
    ]
    confirm_model = FakeChatModel(ModelReply("", (save_call(),)), ModelReply("Hecho."))

    reply_to_chat(confirm_model, reader, writer, history, TODAY, PendingChanges())

    assert reader.get_routine_for_weekday("lunes").name == "Empuje"


def test_resent_exercise_confirmation_does_not_save_twice(reader, writer):
    writer.save_routine(
        RoutineDetail("lunes", "Empuje", (RoutineExercise("Press banca", 4, 8, 60),)),
        replace=False,
    )
    call = ToolCall(
        SAVE_EXERCISE,
        {"routine": "lunes", "name": "Fondos", "sets": 3, "reps": 10, "weight_kg": 0},
    )
    description = proposed_description(reader, writer, call)
    assert "ejercicio 2 de la rutina" in description
    history = confirm(description)

    first = reply_to_chat(
        FakeChatModel(ModelReply("", (call,)), ModelReply("Hecho.")),
        reader, writer, history, TODAY, PendingChanges(),
    )
    second = reply_to_chat(
        FakeChatModel(ModelReply("", (call,)), ModelReply("Hecho.")),
        reader, writer, history, TODAY, PendingChanges(),
    )

    assert APPLIED_PREFIX in first.content
    names = [e.name for e in reader.get_routine_for_weekday("lunes").exercises]
    assert names.count("Fondos") == 1
    assert APPLIED_PREFIX not in second.content
    assert PROPOSAL_PREFIX in second.content
    assert "ejercicio 3 de la rutina" in second.content


@pytest.mark.parametrize("answer", ["sí", "Sí, guárdala.", "vale, gracias"])
def test_plain_confirmation_saves_without_the_model(reader, writer, answer):
    pending = PendingChanges()
    history = propose(reader, writer, pending, save_call())
    model = FakeChatModel(error=ModelUnavailableError())

    reply = reply_to_chat(
        model,
        reader,
        writer,
        [*history, ChatMessage("user", answer)],
        TODAY,
        pending,
    )

    assert model.calls == []
    assert reply.content.startswith(APPLIED_PREFIX)
    assert NOTHING_SAVED not in reply.content
    assert len(reader.get_routines()) == 1


def test_confirmation_with_more_requests_goes_to_the_model(reader, writer):
    pending = PendingChanges()
    history = propose(reader, writer, pending, save_call())
    model = FakeChatModel(ModelReply("¿Cuántas series?"))

    reply = reply_to_chat(
        model,
        reader,
        writer,
        [*history, ChatMessage("user", "sí, pero con más series")],
        TODAY,
        pending,
    )

    assert len(model.calls) == 1
    assert reply.content.startswith("¿Cuántas series?")
    assert reader.get_routines() == []


def test_pending_change_is_applied_only_once(reader, writer):
    pending = PendingChanges()
    history = propose(reader, writer, pending, save_call())
    confirmed = [*history, ChatMessage("user", "sí")]
    reply_to_chat(FakeChatModel(), reader, writer, confirmed, TODAY, pending)
    model = FakeChatModel(ModelReply("Ya está guardada."))

    reply = reply_to_chat(model, reader, writer, confirmed, TODAY, pending)

    assert reply.content == ASK_AGAIN
    assert len(reader.get_routines()) == 1


def test_pending_change_is_not_applied_if_the_day_got_taken(reader, writer):
    pending = PendingChanges()
    history = propose(reader, writer, pending, save_call())
    other = RoutineDetail(
        "lunes", "Otra", (RoutineExercise("Fondos", 3, 10, None),)
    )
    writer.save_routine(other, replace=False)
    model = FakeChatModel(ModelReply("Ese día está ocupado."))

    reply = reply_to_chat(
        model,
        reader,
        writer,
        [*history, ChatMessage("user", "sí")],
        TODAY,
        pending,
    )

    assert reply.content == ASK_AGAIN
    assert [routine.name for routine in reader.get_routines()] == ["Otra"]


def test_unrequested_loads_are_left_empty(reader, writer):
    model = FakeChatModel(
        ModelReply("", (save_call(),)), ModelReply("Te la preparo.")
    )

    reply = ask(model, reader, writer, "rutina para el lunes")

    assert "sin series ni repeticiones, sin peso" in reply.content
