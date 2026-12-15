import pytest
from fastapi.testclient import TestClient

from app.api.model.routines import MAX_ROUTINE_EXERCISES
from app.application import create_app
from app.database.sqlite.initialize import initialize_database

@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return path


@pytest.fixture
def client(database_path):
    return TestClient(
        create_app(chat_model=object(), database_path=database_path),
        raise_server_exceptions=False,
    )


def push_routine(client, weekday, name, exercises, replace=False):
    return client.put(
        f"/routines/{weekday}",
        params={"replace": replace},
        json={"name": name, "exercises": exercises},
    )


def test_list_routines_empty(client):
    response = client.get("/routines")
    assert response.status_code == 200
    assert response.json() == []


def test_save_list_and_get_routine(client):
    exercises = [{"name": "Press", "sets": 3, "reps": 10, "weight_kg": 60.0}]
    assert push_routine(client, "lunes", "Empuje", exercises).status_code == 200
    one = client.get("/routines/lunes")
    assert one.status_code == 200
    assert one.json() == {
        "weekday": "lunes",
        "name": "Empuje",
        "exercises": [
            {"name": "Press", "sets": 3, "reps": 10, "weight_kg": 60.0}
        ],
    }
    listed = client.get("/routines")
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_get_routine_not_found(client):
    response = client.get("/routines/martes")
    assert response.status_code == 404
    assert response.json() == {"detail": "Rutina no encontrada."}


def test_invalid_weekday_returns_422(client):
    response = client.get("/routines/invalido")
    assert response.status_code == 422


def test_day_taken_without_replace_returns_409(client):
    exercises = [{"name": "A", "sets": 1, "reps": 1}]
    push_routine(client, "lunes", "Uno", exercises)
    second = push_routine(client, "lunes", "Dos", exercises, replace=False)
    assert second.status_code == 409
    assert second.json() == {"detail": "El día ya tiene otra rutina."}


def test_save_with_replace(client):
    exercises = [{"name": "A", "sets": 1, "reps": 1}]
    push_routine(client, "lunes", "Uno", exercises)
    replaced = push_routine(
        client,
        "lunes",
        "Dos",
        [{"name": "B", "sets": 2, "reps": 3, "weight_kg": None}],
        replace=True,
    )
    assert replaced.status_code == 200
    assert replaced.json()["name"] == "Dos"
    assert replaced.json()["exercises"][0]["name"] == "B"


def test_edit_and_delete_routine(client):
    exercises = [{"name": "Sentadilla", "sets": 4, "reps": 6}]
    push_routine(client, "miercoles", "Pierna", exercises)
    edited = client.patch(
        "/routines/miercoles",
        json={"name": "Pierna media", "new_weekday": "jueves"},
    )
    assert edited.status_code == 200
    assert edited.json()["weekday"] == "jueves"
    assert client.get("/routines/miercoles").status_code == 404
    deleted = client.delete("/routines/jueves")
    assert deleted.status_code == 204
    assert client.get("/routines/jueves").status_code == 404


def test_exercise_crud(client):
    push_routine(
        client,
        "viernes",
        "Tiron",
        [{"name": "Remo", "sets": 3, "reps": 8}],
    )
    created = client.post(
        "/routines/viernes/exercises",
        json={"name": "Curl", "sets": 2, "reps": 12, "weight_kg": 10.0},
    )
    assert created.status_code == 201
    assert len(created.json()["exercises"]) == 2
    updated = client.put(
        "/routines/viernes/exercises/2",
        json={"name": "Curl martillo", "sets": 3, "reps": 10, "weight_kg": 12.0},
    )
    assert updated.status_code == 200
    assert updated.json()["exercises"][1]["name"] == "Curl martillo"
    removed = client.delete("/routines/viernes/exercises/1")
    assert removed.status_code == 204
    routine = client.get("/routines/viernes").json()
    assert len(routine["exercises"]) == 1
    assert routine["exercises"][0]["name"] == "Curl martillo"


def test_delete_missing_exercise_returns_404(client):
    push_routine(
        client,
        "sabado",
        "Full",
        [{"name": "X", "sets": 1, "reps": 1}],
    )
    response = client.delete("/routines/sabado/exercises/9")
    assert response.status_code == 404
    assert response.json() == {"detail": "Ejercicio no encontrado."}


def test_validation_error_on_save(client):
    response = push_routine(client, "domingo", "", [])
    assert response.status_code == 422


def test_save_exercise_rejects_more_than_the_maximum(client):
    exercises = [
        {"name": f"E{index}", "sets": 1, "reps": 1}
        for index in range(MAX_ROUTINE_EXERCISES)
    ]
    assert push_routine(client, "lunes", "Tope", exercises).status_code == 200
    extra = client.post(
        "/routines/lunes/exercises",
        json={"name": "De más", "sets": 1, "reps": 1},
    )
    assert extra.status_code == 422
    assert extra.json() == {
        "detail": (
            f"La rutina admite como mucho {MAX_ROUTINE_EXERCISES} ejercicios."
        )
    }
    assert len(client.get("/routines/lunes").json()["exercises"]) == (
        MAX_ROUTINE_EXERCISES
    )