import json
import logging
import sqlite3
import traceback
from datetime import date

import httpx
import ollama
import pytest
from fastapi.testclient import TestClient
from starlette import testclient as starlette_testclient

from app.application import create_app
from app.database.dao.exercises import create_exercise
from app.database.dao.routines import create_routine
from app.llm.model.ollama_chat import OllamaChatModel
from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.services.chat.prompts import SYSTEM_PROMPT
from app.services.routine_changes.confirmation import APPLIED_PREFIX
from app.services.routine_changes.confirmation import PROPOSAL_PREFIX
from app.services.chat_tools.definitions import (
    GET_CATALOG_EXERCISES,
    GET_ROUTINE_FOR_DAY,
)
from app.services.chat_tools.execution import weekday_for
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply

SECRET_TEXT = "me-duele-la-rodilla-izquierda"
# Sin articulaciones: no activa las comprobaciones que leen el catálogo antes.
NEUTRAL_SECRET = "texto-privado-del-usuario"
MONDAY = date(2026, 12, 14)


class FakeChatModel:
    def __init__(self, reply="respuesta del doble", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def chat(self, messages, tools=()):
        self.calls.append(list(messages))
        if self.error:
            raise self.error
        return ModelReply(self.reply)


class ScriptedChatModel:
    """Devuelve las respuestas programadas, en orden."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, messages, tools=()):
        self.calls.append(list(messages))
        return self.replies[len(self.calls) - 1]


class ScriptedClient:
    """Cliente de `ollama` doble: un mensaje o un error por llamada."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        step = self.steps[len(self.calls) - 1]
        if isinstance(step, Exception):
            raise step
        return ollama.ChatResponse(message=step)


def tool_message(name, arguments):
    function = ollama.Message.ToolCall.Function(name=name, arguments=arguments)
    return ollama.Message(
        role="assistant",
        content="",
        tool_calls=[ollama.Message.ToolCall(function=function)],
    )


def tool_client(chat_model, database_path, **kwargs):
    app = create_app(
        chat_model=chat_model, database_path=database_path, **kwargs
    )
    return TestClient(app, raise_server_exceptions=False)


class FailingClient:
    def __init__(self, error):
        self.error = error

    def chat(self, **kwargs):
        raise self.error


class ReplyingClient:
    def __init__(self, content):
        self.content = content

    def chat(self, **kwargs):
        return ollama.ChatResponse(
            message=ollama.Message(role="assistant", content=self.content)
        )


def user(content):
    return {"role": "user", "content": content}


def assistant(content):
    return {"role": "assistant", "content": content}


def conversation(length):
    """Conversación que alterna roles y termina siempre en `user`."""
    return [
        user(f"m{i}") if (length - i) % 2 == 1 else assistant(f"m{i}")
        for i in range(length)
    ]


@pytest.fixture
def model():
    return FakeChatModel()


@pytest.fixture
def client(model, database_path):
    # Reloj fijo: el día del prompt no cambia a medianoche.
    return TestClient(
        create_app(
            chat_model=model, database_path=database_path, today=lambda: MONDAY
        )
    )


def post(client, messages):
    return client.post("/chat", json={"messages": messages})


def test_chat_returns_model_reply(client):
    response = post(client, [user("¿Cómo hago una sentadilla?")])

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "message": {"role": "assistant", "content": "respuesta del doble"}
    }


def system_message():
    weekday = weekday_for(MONDAY)
    return ChatMessage("system", f"{SYSTEM_PROMPT} Hoy es {weekday}.")


def test_chat_sends_history_in_order(client, model):
    post(client, [user("uno"), assistant("dos"), user("tres")])

    assert model.calls == [
        [
            system_message(),
            ChatMessage("user", "uno"),
            ChatMessage("assistant", "dos"),
            ChatMessage("user", "tres"),
        ]
    ]


def test_requests_do_not_share_history(client, model):
    post(client, [user("primera")])
    post(client, [user("segunda")])

    assert model.calls[1] == [
        system_message(),
        ChatMessage("user", "segunda"),
    ]


def failing_ollama_client(error, database_path):
    chat_model = OllamaChatModel("modelo-configurado", FailingClient(error))
    return TestClient(
        create_app(chat_model=chat_model, database_path=database_path)
    )


def test_ollama_down_returns_503(caplog, database_path):
    client = failing_ollama_client(ConnectionError("sin conexión"), database_path)

    with caplog.at_level(logging.DEBUG):
        response = post(client, [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert response.json()["detail"].strip()
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text


def test_missing_model_returns_503_with_model_name(caplog, database_path):
    client = failing_ollama_client(
        ollama.ResponseError("not found", status_code=404), database_path
    )

    with caplog.at_level(logging.DEBUG):
        response = post(client, [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert "modelo-configurado" in response.json()["detail"]
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text


def test_model_without_tools_returns_503_with_fixed_detail(caplog, database_path):
    ollama_text = f"texto-de-ollama does not support tools {SECRET_TEXT}"
    client = failing_ollama_client(
        ollama.ResponseError(ollama_text, status_code=400), database_path
    )

    with caplog.at_level(logging.DEBUG):
        response = post(client, [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert response.json() == {
        "detail": (
            "El modelo modelo-configurado no admite funciones. "
            "Usa un modelo que las admita y vuelve a arrancar el servidor."
        )
    }
    for text in ("texto-de-ollama", "does not support", SECRET_TEXT):
        assert text not in response.text
        assert text not in caplog.text


def test_message_limit(client, model):
    response = post(client, conversation(51))

    assert response.status_code == 422
    assert set(response.json()) == {"detail", "code"}
    assert response.json()["code"] == "conversation_limit"
    assert isinstance(response.json()["detail"], str)
    assert response.json()["detail"].strip()
    assert model.calls == []

    assert post(client, conversation(50)).status_code == 200
    assert len(model.calls[0]) == 51  # prompt de sistema y 50 mensajes


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"messages": []},
        {"messages": [{"role": "system", "content": SECRET_TEXT}]},
        {"messages": [{"role": "tool", "content": SECRET_TEXT}, user("hola")]},
        {"messages": [user("")]},
        {"messages": [{"role": "user"}]},
        {"messages": [user(SECRET_TEXT), assistant("vale")]},
        {"messages": [user("   ")]},
        {"messages": [user("\n")]},
        {"messages": [user(" \t\n "), assistant("vale"), user("hola")]},
    ],
    ids=[
        "sin_messages",
        "lista_vacia",
        "rol_system",
        "rol_desconocido",
        "content_vacio",
        "content_ausente",
        "ultimo_no_user",
        "content_solo_espacios",
        "content_solo_salto_de_linea",
        "blanco_antes_del_ultimo",
    ],
)
def test_invalid_body_returns_422(client, model, body):
    response = client.post("/chat", json=body)

    assert response.status_code == 422
    assert "code" not in response.json()
    assert model.calls == []

    # Un mensaje en blanco: `detail` nombra el campo y no repite lo enviado.
    for index, message in enumerate(body.get("messages", [])):
        content = message.get("content")
        if content and content.isspace():
            [error] = response.json()["detail"]
            assert set(error) == {"loc", "msg", "type"}
            assert error["loc"] == ["body", "messages", index, "content"]
            assert content not in error["msg"]
            assert content not in response.text


@pytest.mark.parametrize(
    "content, content_type",
    [
        (f'{{"messages": [{{"role": "x", "content": "{SECRET_TEXT}"}}]}}', None),
        (f'{{"messages": "{SECRET_TEXT}"}}', None),
        (f'{{"messages": [{{"content": "{SECRET_TEXT}"}}]}}', None),
        (
            f'{{"messages": [{{"role": "{SECRET_TEXT}", "content": "a"}}]}}',
            None,
        ),
        (f'{{"messages": ["{SECRET_TEXT}"', None),
        (SECRET_TEXT, "text/plain"),
    ],
    ids=[
        "rol_invalido",
        "messages_no_lista",
        "sin_rol",
        "texto_en_rol",
        "json_roto",
        "no_json",
    ],
)
def test_validation_error_does_not_echo_input(
    client, model, caplog, content, content_type
):
    with caplog.at_level(logging.DEBUG):
        response = client.post(
            "/chat",
            content=content,
            headers={"content-type": content_type or "application/json"},
        )

    assert response.status_code == 422
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text
    for error in response.json()["detail"]:
        assert set(error) == {"loc", "msg", "type"}
    assert model.calls == []


def test_content_with_surrounding_spaces_is_kept(client, model):
    content = "  \t¿Cómo hago una sentadilla?\n  "

    response = post(client, [user(content)])

    assert response.status_code == 200
    assert model.calls[0][1:] == [ChatMessage("user", content)]


def test_test_client_uses_httpx2():
    assert starlette_testclient.httpx.__name__ == "httpx2"
    # `httpx` sigue instalado para el adaptador de Ollama.
    assert httpx.__name__ == "httpx"


def test_extra_fields_are_not_sent_to_model(client, model):
    response = client.post(
        "/chat",
        json={
            "messages": [{**user("hola"), "name": "Ana", "images": ["x"]}],
            "model": "otro",
        },
    )

    assert response.status_code == 200
    assert model.calls[0][1:] == [ChatMessage("user", "hola")]


def test_unexpected_model_error_returns_500(caplog, database_path):
    error = ollama.ResponseError("causa interna", status_code=500)
    app = create_app(
        chat_model=OllamaChatModel("m", FailingClient(error)),
        database_path=database_path,
    )

    with caplog.at_level(logging.DEBUG):
        response = post(
            TestClient(app, raise_server_exceptions=False), [user(SECRET_TEXT)]
        )

    assert response.status_code == 500
    assert "causa interna" not in response.text
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text

    # La excepción llega al servidor (que la registra) sin los mensajes.
    with pytest.raises(RuntimeError) as raised:
        post(TestClient(app), [user(SECRET_TEXT)])
    assert str(raised.value) == "Ollama respondió 500"


@pytest.mark.parametrize(
    "error",
    [httpx.ReadError("corte"), httpx.RemoteProtocolError("corte")],
    ids=["red", "protocolo_remoto"],
)
def test_connection_cut_returns_503(caplog, error, database_path):
    stopped = post(
        failing_ollama_client(ConnectionError("sin conexión"), database_path),
        [user("hola")],
    )

    with caplog.at_level(logging.DEBUG):
        response = post(
            failing_ollama_client(error, database_path), [user(SECRET_TEXT)]
        )

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert response.json()["detail"].strip()
    # El mismo `detail` que con Ollama parado.
    assert response.json() == stopped.json()
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text


@pytest.mark.parametrize(
    "content", [None, "", "  \n\t "], ids=["ausente", "vacio", "espacios"]
)
def test_empty_model_reply_returns_500(caplog, content, database_path):
    app = create_app(
        chat_model=OllamaChatModel("m", ReplyingClient(content)),
        database_path=database_path,
    )

    with caplog.at_level(logging.DEBUG):
        response = post(
            TestClient(app, raise_server_exceptions=False), [user(SECRET_TEXT)]
        )

    assert response.status_code == 500
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text

    # La causa llega al servidor (que la registra) sin los mensajes.
    with pytest.raises(RuntimeError) as raised:
        post(TestClient(app), [user(SECRET_TEXT)])
    assert str(raised.value).strip()
    assert SECRET_TEXT not in str(raised.value)


@pytest.mark.parametrize(
    "call",
    [
        ToolCall("borrar-" + SECRET_TEXT, {}),
        ToolCall(GET_ROUTINE_FOR_DAY, {"day": SECRET_TEXT}),
        ToolCall(GET_CATALOG_EXERCISES, {"level": SECRET_TEXT}),
        ToolCall(GET_CATALOG_EXERCISES, {"excluded_joints": [SECRET_TEXT]}),
        ToolCall(GET_CATALOG_EXERCISES, {"excluded_joints": 0}),
        ToolCall(GET_CATALOG_EXERCISES, {"excluded_joints": False}),
        ToolCall(GET_CATALOG_EXERCISES, {"excluded_joints": {}}),
    ],
    ids=[
        "funcion",
        "dia",
        "filtro",
        "articulacion",
        "articulaciones_cero",
        "articulaciones_falso",
        "articulaciones_objeto_vacio",
    ],
)
def test_invalid_tool_call_still_returns_200(database_path, call):
    model = ScriptedChatModel(ModelReply("", (call,)), ModelReply("final"))

    response = post(tool_client(model, database_path), [user("hola")])

    assert response.status_code == 200
    body = response.json()
    assert body == {"message": {"role": "assistant", "content": "final"}}
    result = model.calls[1][-1]
    assert result.role == "tool"
    assert set(json.loads(result.content)) == {"error"}
    assert SECRET_TEXT not in result.content


def test_tool_arguments_not_in_response_or_logs(database_path, caplog):
    client = ScriptedClient(
        tool_message(
            GET_CATALOG_EXERCISES,
            {"muscle_group": "cuadriceps", "excluded_joints": ["rodilla"]},
        ),
        ollama.Message(role="assistant", content="final"),
    )
    test_client = tool_client(OllamaChatModel("m", client), database_path)

    with caplog.at_level(logging.DEBUG):
        response = post(test_client, [user(SECRET_TEXT)])

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "message": {
            "role": "assistant",
            "content": f"{PROFESSIONAL_NOTICE}\n\nfinal",
        }
    }
    assert GET_CATALOG_EXERCISES not in response.text
    assert "excluded_joints" not in response.text
    assert SECRET_TEXT not in caplog.text
    assert "rodilla" not in caplog.text
    assert "tools" in client.calls[0]
    assert "tools" not in client.calls[1]


def test_today_is_read_on_each_request(database_path):
    days = iter([date(2026, 12, 14), date(2026, 12, 15)])
    call = ModelReply("", (ToolCall(GET_ROUTINE_FOR_DAY, {"day": "hoy"}),))
    model = ScriptedChatModel(call, ModelReply("uno"), call, ModelReply("dos"))
    client = tool_client(model, database_path, today=lambda: next(days))

    post(client, [user("hola")])
    post(client, [user("hola")])

    assert json.loads(model.calls[1][-1].content)["dia"] == "lunes"
    assert json.loads(model.calls[3][-1].content)["dia"] == "martes"


def test_routine_reaches_the_model_from_the_database(database_path):
    connection = sqlite3.connect(database_path)
    try:
        create_routine(connection, weekday="lunes", name="Empuje")
        connection.commit()
    finally:
        connection.close()
    model = ScriptedChatModel(
        ModelReply("", (ToolCall(GET_ROUTINE_FOR_DAY, {"day": "lunes"}),)),
        ModelReply("final"),
    )

    response = post(tool_client(model, database_path), [user("hola")])

    assert response.status_code == 200
    assert json.loads(model.calls[1][-1].content) == {
        "dia": "lunes",
        "rutina": {"nombre": "Empuje", "ejercicios": []},
    }


@pytest.mark.parametrize(
    "content",
    [None, b"esto no es una base de datos" * 100],
    ids=["ausente", "danado"],
)
def test_database_error_returns_500(tmp_path, caplog, content):
    database_path = tmp_path / "mango.db"
    if content is not None:
        database_path.write_bytes(content)
    call = ToolCall(GET_CATALOG_EXERCISES, {"excluded_joints": ["rodilla"]})
    model = ScriptedChatModel(ModelReply("", (call,)), ModelReply("final"))

    with caplog.at_level(logging.DEBUG):
        response = post(tool_client(model, database_path), [user(NEUTRAL_SECRET)])

    assert response.status_code == 500
    assert NEUTRAL_SECRET not in response.text
    assert NEUTRAL_SECRET not in caplog.text
    assert "rodilla" not in caplog.text
    # El catálogo se lee antes de llamar al modelo para reconocer ejercicios.
    assert model.calls == []
    assert database_path.exists() == (content is not None)

    # La excepción llega al servidor sin la conversación ni la articulación.
    again = ScriptedChatModel(ModelReply("", (call,)))
    raising = TestClient(
        create_app(chat_model=again, database_path=database_path)
    )
    with pytest.raises(sqlite3.DatabaseError) as raised:
        post(raising, [user(NEUTRAL_SECRET)])
    assert NEUTRAL_SECRET not in str(raised.value)
    assert "rodilla" not in str(raised.value)


@pytest.mark.parametrize(
    "error",
    [ConnectionError("sin conexión"), ollama.ResponseError("no", 404)],
    ids=["parado", "sin_modelo"],
)
def test_ollama_error_on_second_call_returns_503(database_path, caplog, error):
    client = ScriptedClient(
        tool_message(GET_CATALOG_EXERCISES, {"excluded_joints": ["rodilla"]}),
        error,
    )
    test_client = tool_client(OllamaChatModel("m", client), database_path)

    with caplog.at_level(logging.DEBUG):
        response = post(test_client, [user(SECRET_TEXT)])

    assert response.status_code == 503
    assert set(response.json()) == {"detail"}
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text
    assert "rodilla" not in caplog.text


def test_ollama_500_in_a_tool_turn_keeps_its_text_out_of_logs(
    database_path, caplog
):
    ollama_text = "salida-del-modelo-con-rodilla"

    def failing_client(**kwargs):
        client = ScriptedClient(
            tool_message(
                GET_CATALOG_EXERCISES, {"excluded_joints": ["rodilla"]}
            ),
            ollama.ResponseError(ollama_text, status_code=500),
        )
        app = create_app(
            chat_model=OllamaChatModel("m", client),
            database_path=database_path,
        )
        return TestClient(app, **kwargs), client

    test_client, client = failing_client(raise_server_exceptions=False)
    with caplog.at_level(logging.DEBUG):
        response = post(test_client, [user(SECRET_TEXT)])

    assert response.status_code == 500
    assert len(client.calls) == 2
    for text in (ollama_text, SECRET_TEXT, "rodilla"):
        assert text not in response.text
        assert text not in caplog.text

    # La traza que registra el servidor, con sus excepciones encadenadas.
    raising, _ = failing_client()
    with pytest.raises(RuntimeError) as raised:
        post(raising, [user(SECRET_TEXT)])
    trace = "".join(traceback.format_exception(raised.value))
    assert "Ollama respondió 500" in trace
    assert "ResponseError" not in trace
    for text in (ollama_text, SECRET_TEXT):
        assert text not in trace


ROUTINE_ARGUMENTS = {
    "day": "jueves",
    "name": "Pierna",
    "exercises": [
        {"name": "Sentadilla", "sets": 4, "reps": 6, "weight_kg": 80},
        {"name": "Zancadas", "sets": 3, "reps": 10, "weight_kg": None},
    ],
}
WRITE_TOOL_NAMES = frozenset(
    {
        "save_routine",
        "edit_routine",
        "delete_routine",
        "save_exercise",
        "edit_exercise",
        "delete_exercise",
    }
)
SOFTER_EDIT = {
    "routine": "lunes",
    "exercise": "Sentadilla",
    "name": "Sentadilla",
    "sets": 2,
    "reps": 6,
    "weight_kg": 60,
}


def stored_routines(database_path):
    connection = sqlite3.connect(database_path)
    try:
        routines = connection.execute(
            "SELECT dia, nombre FROM rutinas ORDER BY id"
        ).fetchall()
        exercises = connection.execute(
            "SELECT nombre, series, repeticiones, peso_kg FROM ejercicios "
            "ORDER BY orden"
        ).fetchall()
    finally:
        connection.close()
    return routines, exercises


def seed_monday_routine(database_path):
    connection = sqlite3.connect(database_path)
    try:
        routine = create_routine(connection, weekday="lunes", name="Pierna")
        create_exercise(
            connection,
            routine_id=routine.id,
            name="Sentadilla",
            sets=4,
            reps=6,
            weight_kg=80,
            order=1,
        )
        connection.commit()
    finally:
        connection.close()


def tool_names_from_steps(*steps):
    names = []
    for step in steps:
        if isinstance(step, Exception) or not getattr(step, "tool_calls", None):
            continue
        for tool_call in step.tool_calls:
            names.append(tool_call.function.name)
    return names


def scripted_chat(database_path, *steps, **kwargs):
    client = ScriptedClient(*steps)
    app = create_app(
        chat_model=OllamaChatModel("m", client),
        database_path=database_path,
        today=lambda: MONDAY,
        **kwargs,
    )
    return TestClient(app, raise_server_exceptions=False), client


def proposed_text(response):
    return response.json()["message"]["content"]


def test_routine_saved_only_after_confirmation(database_path):
    save = tool_message("save_routine", ROUTINE_ARGUMENTS)
    final = ollama.Message(role="assistant", content="Aquí tienes la rutina.")
    client, _ = scripted_chat(database_path, save, final, save, final)

    first = post(client, [user("hazme una rutina para el jueves con series, reps y peso")])

    assert first.status_code == 200
    content = proposed_text(first)
    for text in ("Pierna", "jueves", "Sentadilla", "Zancadas", "sin peso"):
        assert text in content
    assert stored_routines(database_path) == ([], [])

    second = post(
        client,
        [
            user("hazme una rutina para el jueves con series, reps y peso"),
            assistant(content),
            user("sí"),
        ],
    )

    assert second.status_code == 200
    assert "Cambio guardado" in proposed_text(second)
    assert stored_routines(database_path) == (
        [("jueves", "Pierna")],
        [("Sentadilla", 4, 6, 80.0), ("Zancadas", 3, 10, None)],
    )


def test_rejection_keeps_the_database_unchanged(database_path):
    save = tool_message("save_routine", ROUTINE_ARGUMENTS)
    final = ollama.Message(role="assistant", content="Vale.")
    client, _ = scripted_chat(database_path, save, final, save, final)
    content = proposed_text(post(client, [user("rutina para el jueves")]))

    response = post(
        client,
        [user("rutina para el jueves"), assistant(content), user("no, déjalo")],
    )

    assert response.status_code == 200
    assert "Cambio guardado" not in proposed_text(response)
    assert stored_routines(database_path) == ([], [])


def test_interview_before_catalog_when_preferences_missing(database_path):
    interview = ollama.Message(
        role="assistant",
        content=(
            "¿Cuál es tu objetivo, qué material tienes, tu nivel y qué grupos "
            "musculares te interesan?"
        ),
    )
    client, scripted = scripted_chat(database_path, interview)

    response = post(client, [user("recomiéndame una rutina")])

    assert response.status_code == 200
    text = proposed_text(response).lower()
    for word in ("objetivo", "material", "nivel", "muscular"):
        assert word in text
    assert stored_routines(database_path) == ([], [])
    assert len(scripted.calls) == 1
    assert not tool_names_from_steps(interview)


def test_preferences_in_thread_allow_catalog_without_save(database_path):
    catalog = tool_message(
        GET_CATALOG_EXERCISES, {"muscle_group": "pecho", "level": "intermedio"}
    )
    proposal = ollama.Message(
        role="assistant",
        content="Press banca 4 series de 8 repeticiones con 40 kg.",
    )
    client, scripted = scripted_chat(database_path, catalog, proposal)
    prompt = (
        "Objetivo ganar masa, material mancuernas, nivel intermedio y me "
        "interesa pecho. Recomiéndame una rutina."
    )

    response = post(client, [user(prompt)])

    assert response.status_code == 200
    assert "Press banca" in proposed_text(response)
    assert stored_routines(database_path) == ([], [])
    assert len(scripted.calls) == 2
    assert tool_names_from_steps(catalog) == [GET_CATALOG_EXERCISES]
    assert WRITE_TOOL_NAMES.isdisjoint(tool_names_from_steps(catalog, proposal))


def test_daily_adaptation_keeps_the_database_unchanged(database_path):
    seed_monday_routine(database_path)
    steps = (
        tool_message(GET_ROUTINE_FOR_DAY, {"day": "hoy"}),
        ollama.Message(
            role="assistant",
            content="Hoy haz Sentadilla con 2 series de 6 repeticiones a 60 kg.",
        ),
    )
    client, scripted = scripted_chat(database_path, *steps)
    before = stored_routines(database_path)

    response = post(
        client, [user("hoy estoy agotado, adapta el entrenamiento de hoy")]
    )

    assert response.status_code == 200
    assert "2 series" in proposed_text(response)
    assert stored_routines(database_path) == before
    assert len(scripted.calls) == 2
    assert tool_names_from_steps(*steps) == [GET_ROUTINE_FOR_DAY]
    assert json.loads(scripted.calls[1]["messages"][-1]["content"]) == {
        "dia": "lunes",
        "rutina": {
            "nombre": "Pierna",
            "ejercicios": [
                {
                    "nombre": "Sentadilla",
                    "series": 4,
                    "repeticiones": 6,
                    "peso_kg": 80.0,
                }
            ],
        },
    }


def test_adaptation_without_saved_routine_does_not_write(database_path):
    steps = (
        tool_message(GET_ROUTINE_FOR_DAY, {"day": "hoy"}),
        ollama.Message(
            role="assistant",
            content=(
                "No tienes rutina guardada para hoy; puedo recomendarte una "
                "con una entrevista breve."
            ),
        ),
    )
    client, scripted = scripted_chat(database_path, *steps)

    response = post(client, [user("estoy muy cansado, adapta el entreno de hoy")])

    assert response.status_code == 200
    assert "rutina" in proposed_text(response).lower()
    assert stored_routines(database_path) == ([], [])
    assert len(scripted.calls) == 2
    assert WRITE_TOOL_NAMES.isdisjoint(tool_names_from_steps(*steps))
    assert json.loads(scripted.calls[1]["messages"][-1]["content"]) == {
        "dia": "lunes",
        "rutina": None,
    }


def test_permanent_adaptation_saved_after_confirmation(database_path):
    seed_monday_routine(database_path)
    routine = tool_message(GET_ROUTINE_FOR_DAY, {"day": "hoy"})
    adapt = ollama.Message(
        role="assistant", content="Hoy baja Sentadilla a 2 series de 6 a 60 kg."
    )
    edit = tool_message("edit_exercise", SOFTER_EDIT)
    final = ollama.Message(role="assistant", content="Queda aplicado.")
    client, _ = scripted_chat(
        database_path,
        routine,
        adapt,
        edit,
        final,
        edit,
        final,
    )
    tired = post(
        client, [user("hoy estoy cansado, adapta el entrenamiento de hoy")]
    )
    adapt_text = proposed_text(tired)
    permanent = post(
        client,
        [
            user("hoy estoy cansado, adapta el entrenamiento de hoy"),
            assistant(adapt_text),
            user("deja fijo ese cambio de series, reps y peso"),
        ],
    )
    proposal = proposed_text(permanent)
    assert PROPOSAL_PREFIX in proposal
    assert stored_routines(database_path)[1] == [("Sentadilla", 4, 6, 80.0)]

    confirmed = post(
        client,
        [
            user("hoy estoy cansado, adapta el entrenamiento de hoy"),
            assistant(adapt_text),
            user("deja fijo ese cambio de series, reps y peso"),
            assistant(proposal),
            user("sí"),
        ],
    )

    assert confirmed.status_code == 200
    assert APPLIED_PREFIX in proposed_text(confirmed)
    assert stored_routines(database_path)[1] == [("Sentadilla", 2, 6, 60.0)]


def test_permanent_adaptation_without_confirmation_keeps_routine(database_path):
    seed_monday_routine(database_path)
    edit = tool_message("edit_exercise", SOFTER_EDIT)
    final = ollama.Message(role="assistant", content="Te lo propongo.")
    client, _ = scripted_chat(database_path, edit, final, edit, final)
    content = proposed_text(
        post(client, [user("deja fijo en la rutina bajar las series de hoy")])
    )

    response = post(
        client,
        [
            user("deja fijo en la rutina bajar las series de hoy"),
            assistant(content),
            user("no, mejor no"),
        ],
    )

    assert response.status_code == 200
    assert APPLIED_PREFIX not in proposed_text(response)
    assert stored_routines(database_path)[1] == [("Sentadilla", 4, 6, 80.0)]


def test_question_after_permanent_proposal_does_not_save(database_path):
    seed_monday_routine(database_path)
    edit = tool_message("edit_exercise", SOFTER_EDIT)
    final = ollama.Message(role="assistant", content="Te lo propongo.")
    client, _ = scripted_chat(database_path, edit, final, edit, final)
    content = proposed_text(
        post(client, [user("quiero dejar fijo el cambio de series de hoy")])
    )

    response = post(
        client,
        [
            user("quiero dejar fijo el cambio de series de hoy"),
            assistant(content),
            user("¿Cuánto durará ese cambio en la rutina?"),
        ],
    )

    assert response.status_code == 200
    assert APPLIED_PREFIX not in proposed_text(response)
    assert stored_routines(database_path)[1] == [("Sentadilla", 4, 6, 80.0)]


def test_recommendation_saved_after_confirmation(database_path):
    catalog = tool_message(GET_CATALOG_EXERCISES, {"muscle_group": "pecho"})
    save = tool_message("save_routine", ROUTINE_ARGUMENTS)
    final = ollama.Message(role="assistant", content="Listo.")
    client, _ = scripted_chat(
        database_path,
        catalog,
        ollama.Message(role="assistant", content="Te recomiendo Sentadilla."),
        save,
        final,
        save,
        final,
    )
    recommendation = proposed_text(post(client, [user("recomiéndame ejercicios")]))

    proposal = proposed_text(
        post(
            client,
            [
                user("recomiéndame ejercicios"),
                assistant(recommendation),
                user("guárdalos como rutina del jueves"),
            ],
        )
    )
    assert stored_routines(database_path) == ([], [])

    response = post(
        client,
        [
            user("recomiéndame ejercicios"),
            assistant(recommendation),
            user("guárdalos como rutina del jueves"),
            assistant(proposal),
            user("vale"),
        ],
    )

    assert response.status_code == 200
    routines, exercises = stored_routines(database_path)
    assert routines == [("jueves", "Pierna")]
    assert [e[0] for e in exercises] == ["Sentadilla", "Zancadas"]


def test_taken_day_asks_instead_of_proposing(database_path):
    connection = sqlite3.connect(database_path)
    try:
        create_routine(connection, weekday="jueves", name="Vieja")
        connection.commit()
    finally:
        connection.close()
    client, scripted = scripted_chat(
        database_path,
        tool_message("save_routine", ROUTINE_ARGUMENTS),
        ollama.Message(role="assistant", content="¿La reemplazo?"),
    )

    response = post(client, [user("rutina para el jueves")])

    assert response.status_code == 200
    assert proposed_text(response) == "¿La reemplazo?"
    assert stored_routines(database_path)[0] == [("jueves", "Vieja")]
    tool_result = scripted.calls[1]["messages"][-1]
    assert "Vieja" in tool_result["content"]


def test_replace_flow_through_the_api(database_path):
    connection = sqlite3.connect(database_path)
    try:
        create_routine(connection, weekday="jueves", name="Vieja")
        connection.commit()
    finally:
        connection.close()
    replace = tool_message("save_routine", {**ROUTINE_ARGUMENTS, "replace": True})
    final = ollama.Message(role="assistant", content="Hecho.")
    client, _ = scripted_chat(database_path, replace, final, replace, final)
    content = proposed_text(post(client, [user("reemplázala")]))
    assert "Vieja" in content

    post(client, [user("reemplázala"), assistant(content), user("sí")])

    assert stored_routines(database_path)[0] == [("jueves", "Pierna")]


def test_write_arguments_not_in_response_or_logs(database_path, caplog):
    invalid = {"day": SECRET_TEXT, "name": SECRET_TEXT, "exercises": SECRET_TEXT}
    client, _ = scripted_chat(
        database_path,
        tool_message("save_routine", invalid),
        ollama.Message(role="assistant", content="final"),
    )

    with caplog.at_level(logging.DEBUG):
        response = post(client, [user(SECRET_TEXT)])

    assert response.status_code == 200
    assert response.json()["message"]["content"] == (
        f"{PROFESSIONAL_NOTICE}\n\nfinal"
    )
    assert SECRET_TEXT not in response.text
    assert SECRET_TEXT not in caplog.text
    assert stored_routines(database_path) == ([], [])


def test_saved_change_is_logged_without_values(database_path, caplog):
    save = tool_message("save_routine", ROUTINE_ARGUMENTS)
    final = ollama.Message(role="assistant", content="Listo.")
    client, _ = scripted_chat(database_path, save, final, save, final)
    content = proposed_text(post(client, [user("rutina")]))

    with caplog.at_level(logging.DEBUG):
        post(client, [user("rutina"), assistant(content), user("sí")])

    assert "save_routine" in caplog.text
    for text in ("Pierna", "jueves", "Sentadilla", "Zancadas", "80"):
        assert text not in caplog.text


class RaisingWriter:
    """Escritor doble: anota la llamada y falla al escribir, como una base bloqueada."""

    def __init__(self):
        self.calls = []

    def save_routine(self, routine, *, replace):
        self.calls.append((routine, replace))
        raise sqlite3.OperationalError("database is locked")


def test_write_to_a_locked_database_returns_500_without_text(
    database_path, caplog
):
    save = tool_message("save_routine", ROUTINE_ARGUMENTS)
    final = ollama.Message(role="assistant", content="Listo.")
    client, _ = scripted_chat(database_path, save, final, save, final)
    content = proposed_text(post(client, [user(NEUTRAL_SECRET)]))
    app = create_app(
        chat_model=OllamaChatModel("m", ScriptedClient(save, final)),
        database_path=database_path,
        today=lambda: MONDAY,
    )
    failing = RaisingWriter()
    app.state.training_writer = failing
    locked = TestClient(app, raise_server_exceptions=False)
    history = [user(NEUTRAL_SECRET), assistant(content), user("sí")]

    with caplog.at_level(logging.DEBUG):
        response = post(locked, history)

    assert response.status_code == 500
    assert len(failing.calls) == 1
    assert failing.calls[0][0].name == "Pierna"
    assert NEUTRAL_SECRET not in response.text
    assert "Pierna" not in response.text
    assert NEUTRAL_SECRET not in caplog.text
    assert stored_routines(database_path) == ([], [])


@pytest.fixture
def app_logger():
    logger = logging.getLogger("app")
    saved = (logger.level, list(logger.handlers))
    logger.handlers.clear()
    yield logger
    logger.setLevel(saved[0])
    logger.handlers[:] = saved[1]


def test_saved_change_reaches_stderr_without_values(
    database_path, app_logger, capsys
):
    save = tool_message("save_routine", ROUTINE_ARGUMENTS)
    final = ollama.Message(role="assistant", content="Listo.")
    client, _ = scripted_chat(database_path, save, final, save, final)
    content = proposed_text(post(client, [user("rutina")]))
    capsys.readouterr()

    response = post(client, [user("rutina"), assistant(content), user("sí")])

    assert response.status_code == 200
    assert "Cambio guardado" in proposed_text(response)
    err = capsys.readouterr().err
    assert "save_routine" in err
    for text in ("Pierna", "jueves", "Sentadilla", "Zancadas", "80", "4"):
        assert text not in err


def test_chat_returns_and_accepts_the_open_flow(database_path, detects_intent):
    opening = ToolCall("open_flow", {"intent": "recommend"})
    model = ScriptedChatModel(
        ModelReply("", (opening,)), ModelReply("¿Qué objetivo tienes?")
    )
    client = tool_client(model, database_path)

    first = client.post("/chat", json={"messages": [user("hazme una rutina")]})
    second = client.post(
        "/chat",
        json={
            "messages": [user("hazme una rutina")],
            "flow": {"intent": "recommend"},
        },
    )

    assert first.json()["flow"] == {
        "intent": "recommend",
        "step": "form",
        "days": [],
    }
    assert second.json()["flow"]["step"] == "text"


def test_chat_rejects_an_unknown_flow(client):
    response = client.post(
        "/chat", json={"messages": [user("hola")], "flow": {"intent": "otro"}}
    )

    assert response.status_code == 422


RECOMMENDATION = {
    "day": "lunes",
    "objective": "fuerza",
    "equipment": ["peso_corporal"],
    "level": "principiante",
    "muscle_groups": ["pecho"],
}


def test_recommendation_returns_a_routine_without_saving_it(database_path):
    model = ScriptedChatModel(ModelReply("sin llamada"))
    client = tool_client(model, database_path)

    response = client.post("/chat/recommendation", json=RECOMMENDATION)

    assert response.status_code == 200
    routine = response.json()["routine"]
    assert routine["weekday"] == "lunes"
    assert routine["exercises"]
    assert stored_routines(database_path) == ([], [])


def test_recommendation_rejects_bad_data_without_repeating_it(client):
    body = {**RECOMMENDATION, "injured_joints": ["hueso-secreto"]}

    response = client.post("/chat/recommendation", json=body)

    assert response.status_code == 422
    assert "hueso-secreto" not in response.text
