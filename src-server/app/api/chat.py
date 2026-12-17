from fastapi import APIRouter, Depends

from app.api.dependencies import get_chat_service
from app.api.errors import (
    MAX_MESSAGES,
    MESSAGE_TOO_LONG_CODE,
    conversation_limit_response,
    model_errors,
    too_long,
    too_long_response,
)
from app.api.model.chat import (
    ChangeItem,
    ChangeRequest,
    ChangeResponse,
    ChatRequest,
    ChatResponse,
    FlowOut,
    MessageOut,
    RecommendationRequest,
    RecommendationResponse,
)
from app.api.model.routines import RoutineExerciseOut, RoutineOut
from app.services.data_model.chat_flow import ChatFlow, RoutineChange
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.model.chat_service import ChatService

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
    if too_long(body.messages[-1:]):
        service.record_rejection("chat", MESSAGE_TOO_LONG_CODE, body.telemetry_consent)
        return too_long_response()
    if len(body.messages) > MAX_MESSAGES:
        return conversation_limit_response()
    messages = [
        ChatMessage(message.role, message.content) for message in body.messages
    ]
    open_flow = (
        ChatFlow(body.flow.intent, "text", body.flow.day) if body.flow else None
    )
    with model_errors():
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
    if too_long(body.messages):
        service.record_rejection(
            "recommend", MESSAGE_TOO_LONG_CODE, body.telemetry_consent
        )
        return too_long_response()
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
    with model_errors():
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
