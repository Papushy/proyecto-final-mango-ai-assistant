import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    get_chat_model,
    get_pending_changes,
    get_today,
    get_training_reader,
    get_training_writer,
    get_usage_store,
)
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
from app.services.chat import reply_to_chat
from app.services.routine_review import decide_change
from app.services.data_model.chat_flow import ChatFlow, RoutineChange
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.model.chat_model import ChatModel
from app.services.model.metered_chat_model import MeteredChatModel
from app.services.model.pending_changes import PendingChanges
from app.services.model.training_reader import TrainingReader
from app.services.model.training_writer import TrainingWriter
from app.services.model.usage_store import UsageStore
from app.services.routine_recommendation import recommend_routine
from app.services.model.errors import (
    ModelNotFoundError,
    ModelUnavailableError,
    ModelWithoutToolsError,
)
MAX_MESSAGES = 50
CONVERSATION_LIMIT_CODE = "conversation_limit"

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    response_model_exclude_none=True,
    responses={422: {"description": "Petición no válida o límite de mensajes."}},
)
def chat(
    body: ChatRequest,
    chat_model: ChatModel = Depends(get_chat_model),
    training_reader: TrainingReader = Depends(get_training_reader),
    training_writer: TrainingWriter = Depends(get_training_writer),
    today: date = Depends(get_today),
    usage_store: UsageStore = Depends(get_usage_store),
    pending_changes: PendingChanges = Depends(get_pending_changes),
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
    chat_id = body.chat_id or uuid4()
    open_flow = (
        ChatFlow(body.flow.intent, "text", body.flow.day) if body.flow else None
    )
    metered_model = MeteredChatModel(chat_model)
    with _model_errors(usage_store, str(chat_id), metered_model):
        reply = reply_to_chat(
            metered_model,
            training_reader,
            training_writer,
            messages,
            today,
            pending_changes,
            detect_intent=open_flow is None,
            flow=open_flow,
        )
    return ChatResponse(
        message=MessageOut(role=reply.role, content=reply.content),
        chat_id=chat_id,
        flow=_flow_out(reply.flow),
    )


@router.post("/chat/recommendation", response_model=RecommendationResponse)
def recommendation(
    body: RecommendationRequest,
    chat_model: ChatModel = Depends(get_chat_model),
    training_reader: TrainingReader = Depends(get_training_reader),
    usage_store: UsageStore = Depends(get_usage_store),
):
    chat_id = body.chat_id or uuid4()
    criteria = RecommendationCriteria(
        day=body.day,
        objective=body.objective,
        equipment=tuple(body.equipment),
        level=body.level,
        muscle_groups=tuple(dict.fromkeys(body.muscle_groups)),
        injured_muscles=tuple(body.injured_muscles),
        injured_joints=tuple(body.injured_joints),
        previous=tuple(body.previous),
    )
    metered_model = MeteredChatModel(chat_model)
    with _model_errors(usage_store, str(chat_id), metered_model):
        result = recommend_routine(
            metered_model,
            training_reader,
            [ChatMessage(m.role, m.content) for m in body.messages],
            criteria,
        )
    routine = result.routine
    return RecommendationResponse(
        message=MessageOut(role="assistant", content=result.content),
        chat_id=chat_id,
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
    training_reader: TrainingReader = Depends(get_training_reader),
    training_writer: TrainingWriter = Depends(get_training_writer),
    today: date = Depends(get_today),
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
    reply = decide_change(
        training_reader, training_writer, today, flow, body.accept
    )
    return ChangeResponse(
        message=MessageOut(role=reply.role, content=reply.content),
        flow=_flow_out(reply.flow),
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
def _model_errors(
    usage_store: UsageStore, chat_id: str, metered_model: MeteredChatModel
) -> Iterator[None]:
    """Traduce los errores del modelo y guarda el consumo de la petición."""
    try:
        yield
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
    finally:
        _record_usage(usage_store, chat_id, metered_model)


def _record_usage(
    usage_store: UsageStore, chat_id: str, metered_model: MeteredChatModel
) -> None:
    # El consumo se guarda aunque la respuesta falle a medias, pero medirlo no
    # puede tumbar el chat. Solo se registra el tipo de error, sin su texto.
    if metered_model.usage.calls == 0:
        return
    try:
        usage_store.record(chat_id, metered_model.usage)
    except (sqlite3.Error, OSError) as error:
        logger.warning("No se pudo guardar el consumo de tokens: %s", type(error).__name__)


def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Sin `input` ni `ctx`: llevan el contenido de la conversación.
    errors = [
        {key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})
