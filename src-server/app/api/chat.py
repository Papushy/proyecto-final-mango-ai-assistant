from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.model.chat import ChatRequest, ChatResponse, MessageIn, MessageOut
from app.services.chat import reply_to_chat
from app.services.data_model.chat_message import ChatMessage
from app.services.model.chat_model import ChatModel
from app.services.model.errors import (
    ModelNotFoundError,
    ModelUnavailableError,
    ModelWithoutToolsError,
)
from app.services.model.training_reader import TrainingReader
from app.services.model.training_writer import TrainingWriter

MAX_MESSAGES = 50
CONVERSATION_LIMIT_CODE = "conversation_limit"


def get_chat_model(request: Request) -> ChatModel:
    return request.app.state.chat_model


def get_training_reader(request: Request) -> TrainingReader:
    return request.app.state.training_reader


def get_training_writer(request: Request) -> TrainingWriter:
    return request.app.state.training_writer


def get_today(request: Request) -> date:
    return request.app.state.today()


router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    responses={422: {"description": "Petición no válida o límite de mensajes."}},
)
def chat(
    body: ChatRequest,
    chat_model: ChatModel = Depends(get_chat_model),
    training_reader: TrainingReader = Depends(get_training_reader),
    training_writer: TrainingWriter = Depends(get_training_writer),
    today: date = Depends(get_today),
):
    if len(body.messages) > MAX_MESSAGES:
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
    messages = [
        ChatMessage(message.role, message.content) for message in body.messages
    ]
    try:
        reply = reply_to_chat(
            chat_model, training_reader, training_writer, messages, today
        )
    except ModelUnavailableError as error:
        raise HTTPException(
            status_code=503,
            detail="Ollama no está en marcha. Arráncalo y vuelve a intentarlo.",
        ) from error
    except ModelNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail=(
                f"El modelo {error.model} no está descargado. "
                "Descárgalo con Ollama y vuelve a intentarlo."
            ),
        ) from error
    except ModelWithoutToolsError as error:
        raise HTTPException(
            status_code=503,
            detail=(
                f"El modelo {error.model} no admite funciones. "
                "Usa un modelo que las admita y vuelve a arrancar el servidor."
            ),
        ) from error
    return ChatResponse(message=MessageOut(role=reply.role, content=reply.content))


def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Sin `input` ni `ctx`: llevan el contenido de la conversación.
    errors = [
        {key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})
