import pytest

import main


@pytest.mark.parametrize(
    "environ, expected",
    [
        ({}, "qwen3.5:9b"),
        ({"MANGO_OLLAMA_MODEL": ""}, "qwen3.5:9b"),
        ({"MANGO_OLLAMA_MODEL": "   "}, "qwen3.5:9b"),
        ({"MANGO_OLLAMA_MODEL": "otro:1b"}, "otro:1b"),
        ({"MANGO_OLLAMA_MODEL": "  otro:1b  "}, "otro:1b"),
    ],
    ids=["falta", "vacia", "solo_espacios", "con_valor", "con_espacios"],
)
def test_model_from_environment(environ, expected):
    assert main.model_from_environment(environ) == expected


def test_app_uses_local_ollama_and_ignores_environment_proxy(monkeypatch):
    created = []
    monkeypatch.setattr(
        main.ollama, "Client", lambda **kwargs: created.append(kwargs) or object()
    )
    monkeypatch.setenv("OLLAMA_HOST", "http://otra-maquina:11434")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:8080")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.invalid:8080")
    monkeypatch.setenv("MANGO_OLLAMA_MODEL", "otro:1b")

    app = main.create_app()

    assert created == [{"host": "http://127.0.0.1:11434", "trust_env": False}]
    assert app.state.chat_model.model == "otro:1b"
