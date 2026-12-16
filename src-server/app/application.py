import logging
import os
import re
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import ollama
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.chat import validation_error_handler
from app.api.routines import router as routines_router
from app.api.usage import router as usage_router
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.model.sqlite_usage_store import SqliteUsageStore
from app.database.sqlite.initialize import DATABASE_PATH, initialize_database
from app.llm.model.ollama_chat import OllamaChatModel
from app.services.model.chat_model import ChatModel
from app.services.model.chat_service import ChatService
from app.services.model.pending_changes import PendingChanges
from app.services.model.routine_service import RoutineService
from app.services.model.usage_service import UsageService

OLLAMA_HOST = "http://127.0.0.1:11434"
HOST_VARIABLE = "MANGO_OLLAMA_HOST"
# Solo nombres de este ordenador. host.docker.internal es el anfitrión visto
# desde un contenedor.
LOCAL_OLLAMA_HOST = re.compile(
    r"http://(127\.0\.0\.1|localhost|\[::1\]|host\.docker\.internal):[0-9]{1,5}"
)
DEFAULT_MODEL = "qwen3.5:4b"
MODEL_VARIABLE = "MANGO_OLLAMA_MODEL"
CLOUD_SUFFIXES = (":cloud", "-cloud")

# WebView de Tauri 2 y Vite (`tauri dev` / `tauri android dev`). El origen es
# el de la app, no la URL del servidor: en Android el Vite de desarrollo se
# sirve en la IP de LAN del PC.
TAURI_CORS_ORIGINS = (
    "http://localhost:1420",
    "http://127.0.0.1:1420",
    "http://[::1]:1420",
    "https://tauri.localhost",
    "http://tauri.localhost",
    "tauri://localhost",
)
TAURI_CORS_ORIGIN_REGEX = (
    r"\Ahttps?://("
    r"localhost"
    r"|127\.0\.0\.1"
    r"|\[::1\]"
    r"|tauri\.localhost"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
    r")(:\d+)?\Z"
)


def model_from_environment(environ: Mapping[str, str]) -> str:
    model = environ.get(MODEL_VARIABLE, "").strip() or DEFAULT_MODEL
    if model.lower().endswith(CLOUD_SUFFIXES):
        raise ValueError(
            f"{MODEL_VARIABLE}={model}: no se admiten modelos de nube"
        )
    return model


def ollama_host_from_environment(environ: Mapping[str, str]) -> str:
    host = environ.get(HOST_VARIABLE, "").strip() or OLLAMA_HOST
    if not LOCAL_OLLAMA_HOST.fullmatch(host):
        raise ValueError(
            f"{HOST_VARIABLE} solo admite Ollama en este ordenador: "
            "http://127.0.0.1, localhost, [::1] o host.docker.internal, "
            "con puerto"
        )
    return host


def _configure_logging() -> None:
    # Solo el logger "app": basicConfig activaría también el INFO de httpx y de
    # otras librerías. Un handler ya puesto se respeta.
    logger = logging.getLogger("app")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(levelname)s:     %(name)s - %(message)s")
        )
        logger.addHandler(handler)


def create_app(
    chat_model: ChatModel | None = None,
    database_path: Path = DATABASE_PATH,
    today: Callable[[], date] = date.today,
) -> FastAPI:
    if chat_model is None:
        # trust_env=False: un proxy del entorno (HTTP_PROXY, ALL_PROXY) no
        # puede desviar la conversación fuera del ordenador.
        chat_model = OllamaChatModel(
            model_from_environment(os.environ),
            ollama.Client(
                host=ollama_host_from_environment(os.environ), trust_env=False
            ),
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        initialize_database(database_path)
        yield

    _configure_logging()
    app = FastAPI(lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(TAURI_CORS_ORIGINS),
        allow_origin_regex=TAURI_CORS_ORIGIN_REGEX,
        allow_methods=["*"],
        allow_headers=["*"],
        allow_private_network=True,
    )
    app.state.chat_model = chat_model
    app.state.training_reader = SqliteTrainingReader(database_path)
    app.state.training_writer = SqliteTrainingWriter(database_path)
    app.state.usage_store = SqliteUsageStore(database_path)
    app.state.today = today
    app.state.pending_changes = PendingChanges()
    # Se leen de app.state en cada petición para poder sustituir un adaptador.
    state = app.state
    state.chat_service = lambda: ChatService(
        state.chat_model,
        state.training_reader,
        state.training_writer,
        state.usage_store,
        state.pending_changes,
        state.today(),
    )
    state.routine_service = lambda: RoutineService(
        state.training_reader, state.training_writer
    )
    state.usage_service = lambda: UsageService(state.usage_store)
    app.include_router(chat_router)
    app.include_router(routines_router)
    app.include_router(usage_router)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    return app


app = create_app()
