from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import initialize_database
from app.domain.data_model.training import RoutineDetail, RoutineExercise
from app.services.chat_tools.definitions import build_tools
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply
from app.services.routine_review.extraction import request_changes


class ScriptedModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, messages, tools=()):
        self.calls.append(list(messages))
        return self.replies[len(self.calls) - 1]


def save(name):
    return ModelReply("", (ToolCall("save_exercise", {"name": name}),))


NO_MORE = ModelReply("no")


def reader(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    SqliteTrainingWriter(path).save_routine(
        RoutineDetail("martes", "Tríceps", (RoutineExercise("Press", 3, 10, None),)),
        replace=False,
    )
    return SqliteTrainingReader(path)


def ask(tmp_path, text, *replies):
    model = ScriptedModel(*replies)
    training_reader = reader(tmp_path)
    calls = request_changes(
        model,
        training_reader,
        [ChatMessage("user", text)],
        ChatFlow("modify", "text", "martes"),
        build_tools(training_reader.get_catalog_filters()),
    )
    return calls, model


def test_asks_again_when_the_message_lists_several_changes(tmp_path):
    calls, model = ask(
        tmp_path,
        "añade flexiones y fondos",
        save("Flexiones"),
        save("Fondos"),
        NO_MORE,
    )

    assert [c.arguments["name"] for c in calls] == ["Flexiones", "Fondos"]
    assert len(model.calls) == 3
    # Las llamadas ya preparadas van en la conversación con su resultado.
    history = model.calls[1]
    assert history[-2].tool_calls == (ToolCall("save_exercise", {"name": "Flexiones"}),)
    assert history[-1].role == "tool"


def test_does_not_ask_again_for_a_single_change(tmp_path):
    calls, model = ask(tmp_path, "añade flexiones", save("Flexiones"))

    assert [c.arguments["name"] for c in calls] == ["Flexiones"]
    assert len(model.calls) == 1


def test_a_repeated_call_is_dropped_and_stops_the_loop(tmp_path):
    calls, model = ask(
        tmp_path, "añade flexiones y fondos", save("Flexiones"), save("flexiones")
    )

    assert [c.arguments["name"] for c in calls] == ["Flexiones"]
    assert len(model.calls) == 2


def test_asks_at_most_three_extra_times(tmp_path):
    calls, model = ask(
        tmp_path,
        "añade a, b, c, d y e",
        *(save(name) for name in "abcde"),
    )

    assert len(model.calls) == 4
    assert len(calls) == 4


def test_does_not_ask_again_when_the_model_groups_the_calls(tmp_path):
    both = ModelReply(
        "",
        (
            ToolCall("save_exercise", {"name": "Flexiones"}),
            ToolCall("save_exercise", {"name": "Fondos"}),
        ),
    )

    calls, model = ask(tmp_path, "añade flexiones y fondos", both)

    assert len(calls) == 2
    assert len(model.calls) == 1
