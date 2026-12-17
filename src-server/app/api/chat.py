from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.dependencies import get_chat_service
from app.api.model.chat import (
    ChangeItem,
    ChangeRequest,
    ChangeResponse,
    ChatRequest,
    ChatResponse,
    FlowOut,
    MessageIn,
    MessageOut,
    RecommendationRequest,
    RecommendationResponse,
)
from app.api.model.routines import RoutineExerciseOut, RoutineOut
from app.services.data_model.chat_flow import ChatFlow, RoutineChange
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.model.chat_service import ChatService
from app.services.model.errors import (
    ModelNotFoundError,
    ModelTimeoutError,
    ModelUnavailableError,
    ModelWithoutToolsError,
    RateLimitedError,
)

MAX_MESSAGES = 50
CONVERSATION_LIMIT_CODE = "conversation_limit"
# Solo los mensajes del usuario: las respuestas del historial pueden ser más largas.
MAX_MESSAGE_LENGTH = 2000
MESSAGE_TOO_LONG_CODE = "message_too_long"

router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    response_model_exclude_none=True,
    responses={422: {"description": "Petición no válida o límite de mensajes."}},
)
def chat(
    body: ChatRequest,
    service: ChatService = Depends(get_chat_service),
):
    if _too_long(body.messages[-1:]):
        service.record_rejection("chat", MESSAGE_TOO_LONG_CODE, body.telemetry_consent)
        return _too_long_response()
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
    open_flow = (
        ChatFlow(body.flow.intent, "text", body.flow.day) if body.flow else None
    )
    with _model_errors():
        reply = service.reply(
            messages, open_flow, body.telemetry_consent, body.beginner
        )
    return ChatResponse(
        message=MessageOut(role=reply.role, content=reply.content),
        flow=_flow_out(reply.flow),
    )


@router.post("/chat/recommendation", response_model=RecommendationResponse)
def recommendation(
    body: RecommendationRequest,
    service: ChatService = Depends(get_chat_service),
):
    if _too_long(body.messages):
        service.record_rejection(
            "recommend", MESSAGE_TOO_LONG_CODE, body.telemetry_consent
        )
        return _too_long_response()
    criteria = RecommendationCriteria(
        day=body.day,
        objective=body.objective,
        equipment=tuple(body.equipment),
        level=body.level,
        muscle_groups=tuple(dict.fromkeys(body.muscle_groups)),
        injured_muscles=tuple(body.injured_muscles),
        injured_joints=tuple(body.injured_joints),
        previous=tuple(body.previous),
        beginner=body.beginner,
        include_loads=body.include_loads,
    )
    with _model_errors():
        result = service.recommend(
            [ChatMessage(m.role, m.content) for m in body.messages],
            criteria,
            body.telemetry_consent,
        )
    routine = result.routine
    return RecommendationResponse(
        message=MessageOut(role="assistant", content=result.content),
        routine=None
        if routine is None
        else RoutineOut(
            weekday=routine.weekday,
            name=routine.name,
            exercises=[
                RoutineExerciseOut(
                    name=e.name, sets=e.sets, reps=e.reps, weight_kg=e.weight_kg
                )
                for e in routine.exercises
            ],
        ),
    )


@router.post(
    "/chat/changes",
    response_model=ChangeResponse,
    response_model_exclude_none=True,
)
def chat_change(
    body: ChangeRequest,
    service: ChatService = Depends(get_chat_service),
):
    flow = ChatFlow(
        body.intent,
        body.step,
        body.day,
        changes=tuple(
            RoutineChange(change.tool, change.arguments)
            for change in body.changes
        ),
    )
    reply = service.decide_change(flow, body.accept, body.telemetry_consent)
    return ChangeResponse(
        message=MessageOut(role=reply.role, content=reply.content),
        flow=_flow_out(reply.flow),
    )


def _too_long(messages: list[MessageIn]) -> bool:
    return any(
        message.role == "user" and len(message.content) > MAX_MESSAGE_LENGTH
        for message in messages
    )


def _too_long_response() -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": (
                f"El mensaje pasa de {MAX_MESSAGE_LENGTH} caracteres. Acórtalo."
            ),
            "code": MESSAGE_TOO_LONG_CODE,
        },
    )


def _flow_out(flow: ChatFlow | None) -> FlowOut | None:
    if flow is None:
        return None
    changes = [
        ChangeItem(tool=change.tool, arguments=dict(change.arguments))
        for change in flow.changes
    ]
    return FlowOut(
        intent=flow.intent,
        step=flow.step,
        day=flow.day,
        days=list(flow.days),
        changes=changes or None,
    )


@contextmanager
def _model_errors() -> Iterator[None]:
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


def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Sin `input` ni `ctx`: llevan el contenido de la conversación.
    errors = [
        {key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})
