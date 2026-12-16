from fastapi import Request

from app.services.model.chat_service import ChatService
from app.services.model.routine_service import RoutineService
from app.services.model.usage_service import UsageService


# La raíz de composición deja en app.state cómo construir cada servicio.
def get_chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service()


def get_routine_service(request: Request) -> RoutineService:
    return request.app.state.routine_service()


def get_usage_service(request: Request) -> UsageService:
    return request.app.state.usage_service()
