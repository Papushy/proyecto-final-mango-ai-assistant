from fastapi.testclient import TestClient

from app import application
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.services.data_model.training import RoutineDetail, RoutineExercise


class _UnusedModel:
    def chat(self, messages, tools=()):
        raise AssertionError("Responder a un cambio no llama al modelo")


def body(accept, tool="delete_exercise"):
    arguments = {"routine": "lunes", "exercise": "Flexiones", "position": 1}
    return {
        "intent": "modify",
        "day": "lunes",
        "accept": accept,
        "changes": [{"tool": tool, "arguments": arguments}],
    }


def client_with_routine(database_path):
    exercises = (RoutineExercise("Flexiones", 3, 10, None),)
    SqliteTrainingWriter(database_path).save_routine(
        RoutineDetail("lunes", "Empuje", exercises), replace=False
    )
    return TestClient(application.create_app(_UnusedModel(), database_path))


def saved_exercises(client):
    return client.get("/routines/lunes").json()["exercises"]


def test_rejected_change_leaves_the_routine(database_path):
    with client_with_routine(database_path) as client:
        response = client.post("/chat/changes", json=body(False))

        assert response.status_code == 200
        assert "flow" not in response.json()
        assert len(saved_exercises(client)) == 1


def test_accepted_change_is_saved(database_path):
    with client_with_routine(database_path) as client:
        response = client.post("/chat/changes", json=body(True))

        assert response.json()["message"]["content"].startswith("Cambio guardado")
        assert saved_exercises(client) == []


def test_other_functions_are_rejected_without_echoing_them(database_path):
    with client_with_routine(database_path) as client:
        response = client.post("/chat/changes", json=body(True, "delete_routine"))

        assert response.status_code == 422
        assert "Flexiones" not in response.text
        assert len(saved_exercises(client)) == 1


def test_accepting_an_adjustment_only_starts_the_review(database_path):
    with client_with_routine(database_path) as client:
        offer = {**body(True), "intent": "adapt", "step": "offer"}

        response = client.post("/chat/changes", json=offer)

        assert response.json()["flow"]["step"] == "review"
        assert len(saved_exercises(client)) == 1
