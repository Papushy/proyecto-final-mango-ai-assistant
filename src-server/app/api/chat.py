from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.services.chat import (
    ChatMessage,
    ChatModel,
    ModelNotFoundError,
    ModelUnavailableError,
    reply_to_chat,
)

MAX_MESSAGES = 50
CONVERSATION_LIMIT_CODE = "conversation_limit"


class MessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, pattern=r"\S")


class ChatRequest(BaseModel):
    messages: list[MessageIn] = Field(min_length=1)

    @field_validator("messages")
    @classmethod
    def _last_message_from_user(cls, messages: list[MessageIn]) -> list[MessageIn]:
        if messages and messages[-1].role != "user":
            raise ValueError("El último mensaje debe tener el rol user.")
        return messages


class MessageOut(BaseModel):
    role: Literal["assistant"]
    content: str


class ChatResponse(BaseModel):
    message: MessageOut


def get_chat_model(request: Request) -> ChatModel:
    return request.app.state.chat_model


router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    responses={422: {"description": "Petición no válida o límite de mensajes."}},
)
def chat(body: ChatRequest, chat_model: ChatModel = Depends(get_chat_model)):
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
        reply = reply_to_chat(chat_model, messages)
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
    return ChatResponse(message=MessageOut(role=reply.role, content=reply.content))


def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Sin `input` ni `ctx`: llevan el contenido de la conversación.
    errors = [
        {key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})
