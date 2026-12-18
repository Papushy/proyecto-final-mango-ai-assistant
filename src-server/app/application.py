import logging
import os
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.errors import validation_error_handler
from app.api.routines import router as routines_router
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.model.sqlite_training_writer import SqliteTrainingWriter
from app.database.sqlite.initialize import DATABASE_PATH, initialize_database
from app.llm.model.groq_chat import TIMEOUT_SECONDS, GroqChatModel
from app.services.model.agent_telemetry import AgentTelemetry
from app.services.model.chat_model import ChatModel
from app.services.model.chat_service import ChatService
from app.services.model.pending_changes import PendingChanges
from app.services.model.rate_limiter import RateLimiter
from app.services.model.routine_service import RoutineService
from app.telemetry.model.posthog_telemetry import NoTelemetry, PosthogTelemetry

DEFAULT_MODEL = "openai/gpt-oss-20b"
MODEL_VARIABLE = "MANGO_GROQ_MODEL"
API_KEY_VARIABLE = "MANGO_GROQ_API_KEY"
# El `.env` de la raíz del proyecto. En el contenedor no existe.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
POSTHOG_KEY_VARIABLE = "MANGO_POSTHOG_KEY"
POSTHOG_HOST_VARIABLE = "MANGO_POSTHOG_HOST"
POSTHOG_HOST = "https://eu.i.posthog.com"
# Solo la región de la UE.
EU_POSTHOG_HOSTS = (POSTHOG_HOST, "https://eu.posthog.com")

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
    return environ.get(MODEL_VARIABLE, "").strip() or DEFAULT_MODEL


def with_env_file(environ: Mapping[str, str], path: Path) -> dict[str, str]:
    """El entorno más las variables del servidor del `.env`; manda el entorno.

    Del fichero no se carga nada más: tiene también claves de desarrollo.
    """
    values = dotenv_values(path)
    merged = {
        name: values[name]
        for name in (
            API_KEY_VARIABLE,
            MODEL_VARIABLE,
            POSTHOG_KEY_VARIABLE,
            POSTHOG_HOST_VARIABLE,
        )
        if values.get(name)
    }
    merged.update({name: value for name, value in environ.items() if value})
    return merged


def telemetry_from_environment(environ: Mapping[str, str]):
    key = environ.get(POSTHOG_KEY_VARIABLE, "").strip()
    if not key:
        return NoTelemetry()
    host = environ.get(POSTHOG_HOST_VARIABLE, "").strip() or POSTHOG_HOST
    if host.rstrip("/") not in EU_POSTHOG_HOSTS:
        raise ValueError(
            f"{POSTHOG_HOST_VARIABLE} solo admite PostHog en la UE: "
            + " o ".join(EU_POSTHOG_HOSTS)
        )
    return PosthogTelemetry(key, host.rstrip("/"))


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
    telemetry: AgentTelemetry | None = None,
) -> FastAPI:
    settings = with_env_file(os.environ, ENV_FILE)
    _configure_logging()

    if chat_model is None:
        api_key = settings.get(API_KEY_VARIABLE, "").strip()
        if not api_key:
            logging.getLogger("app").warning(
                "Falta %s: el chat no funcionará", API_KEY_VARIABLE
            )
        chat_model = GroqChatModel(
            model_from_environment(settings),
            api_key,
            httpx.Client(timeout=TIMEOUT_SECONDS),
        )

    if telemetry is None:
        telemetry = telemetry_from_environment(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        initialize_database(database_path)
        yield
        # Envía lo pendiente; un adaptador de test puede no tener cierre.
        getattr(app.state.telemetry, "shutdown", lambda: None)()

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
    app.state.today = today
    app.state.telemetry = telemetry
    app.state.pending_changes = PendingChanges()
    app.state.rate_limiter = RateLimiter()
    # Se leen de app.state en cada petición para poder sustituir un adaptador.
    state = app.state
    state.chat_service = lambda: ChatService(
        state.chat_model,
        state.training_reader,
        state.training_writer,
        state.telemetry,
        state.pending_changes,
        state.today(),
        state.rate_limiter,
    )
    state.routine_service = lambda: RoutineService(
        state.training_reader, state.training_writer
    )
    app.include_router(chat_router)
    app.include_router(routines_router)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    return app


app = create_app()
