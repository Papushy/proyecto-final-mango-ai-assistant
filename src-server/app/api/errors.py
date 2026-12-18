"""Límites de las peticiones del chat y traducción de errores al protocolo."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.model.chat import MessageIn
from app.services.model.errors import (
    ModelNotFoundError,
    ModelTimeoutError,
    ModelUnavailableError,
    ModelUnauthorizedError,
    RateLimitedError,
)

MAX_MESSAGES = 50
CONVERSATION_LIMIT_CODE = "conversation_limit"
# Solo los mensajes del usuario: las respuestas del historial pueden ser más largas.
MAX_MESSAGE_LENGTH = 2000
MESSAGE_TOO_LONG_CODE = "message_too_long"


def conversation_limit_response() -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": (
                f"La conversación llegó al límite de {MAX_MESSAGES} mensajes. "
                "Empieza una conversación nueva."
            ),
            "code": CONVERSATION_LIMIT_CODE,
        },
    )


def too_long(messages: list[MessageIn]) -> bool:
    return any(
        message.role == "user" and len(message.content) > MAX_MESSAGE_LENGTH
        for message in messages
    )


def too_long_response() -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": (
                f"El mensaje pasa de {MAX_MESSAGE_LENGTH} caracteres. Acórtalo."
            ),
            "code": MESSAGE_TOO_LONG_CODE,
        },
    )


@contextmanager
def model_errors() -> Iterator[None]:
    """Traduce los errores del modelo al protocolo."""
    try:
        yield
    except RateLimitedError as error:
        raise HTTPException(
            status_code=429,
            detail="Demasiadas peticiones seguidas. Espera un minuto.",
        ) from error
    except ModelTimeoutError as error:
        raise HTTPException(
            status_code=504,
            detail="El modelo ha tardado demasiado. Inténtalo de nuevo.",
        ) from error
    except ModelUnavailableError as error:
        raise HTTPException(
            status_code=503,
            detail="No se puede conectar con Groq. Comprueba la conexión a internet.",
        ) from error
    except ModelNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail=(
                f"El modelo {error.model} no está disponible en Groq. "
                "Revisa MANGO_GROQ_MODEL y vuelve a arrancar el servidor."
            ),
        ) from error
    except ModelUnauthorizedError as error:
        raise HTTPException(
            status_code=503,
            detail=(
                "La clave de Groq falta o no es válida. Revisa "
                "MANGO_GROQ_API_KEY y vuelve a arrancar el servidor."
            ),
        ) from error


def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Sin `input` ni `ctx`: llevan el contenido de la conversación.
    errors = [
        {key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})
