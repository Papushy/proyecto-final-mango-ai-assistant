from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.model.chat import ChatRequest, ChatResponse, MessageIn, MessageOut
from app.services.chat import reply_to_chat
from app.services.data_model.chat_message import ChatMessage
from app.services.model.chat_model import ChatModel
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError

MAX_MESSAGES = 50
CONVERSATION_LIMIT_CODE = "conversation_limit"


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
