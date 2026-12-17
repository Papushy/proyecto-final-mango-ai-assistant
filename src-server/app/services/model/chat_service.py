import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date

from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.services.chat.reply import reply_to_chat
from app.services.data_model.agent_event import AgentEvent
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.data_model.routines import RecommendationResult
from app.services.model.agent_telemetry import AgentTelemetry
from app.services.model.chat_model import ChatModel
from app.services.model.errors import (
    ModelNotFoundError,
    ModelTimeoutError,
    ModelUnavailableError,
    ModelWithoutToolsError,
    RateLimitedError,
)
from app.services.model.pending_changes import PendingChanges
from app.services.model.rate_limiter import RateLimiter
from app.services.model.routine_mapping import RoutineMapping
from app.services.routine_recommendation.recommend import recommend_routine
from app.services.routine_review.steps import NOT_APPLIED, decide_change

_ERROR_CODES = {
    ModelUnavailableError: "model_unavailable",
    ModelNotFoundError: "model_not_found",
    ModelWithoutToolsError: "model_without_tools",
    ModelTimeoutError: "model_timeout",
    RateLimitedError: "rate_limited",
}


class ChatService:
    """Casos de uso de la conversación.

    Las métricas solo se envían con el consentimiento de la petición.
    """

    def __init__(
        self,
        chat_model: ChatModel,
        reader: TrainingReader,
        writer: TrainingWriter,
        telemetry: AgentTelemetry,
        pending_changes: PendingChanges,
        today: date,
        rate_limiter: RateLimiter,
    ) -> None:
        self._chat_model = chat_model
        self._reader = reader
        self._writer = writer
        self._telemetry = telemetry
        self._pending_changes = pending_changes
        self._today = today
        self._rate_limiter = rate_limiter

    def reply(
        self,
        messages: Sequence[ChatMessage],
        flow: ChatFlow | None,
        consent: bool = False,
        beginner: bool = False,
    ) -> ChatMessage:
        """Responde al último mensaje; sin flujo abierto detecta la intención."""
        with self._tracked(consent, flow.intent if flow else "chat") as event:
            self._check_rate()
            reply = reply_to_chat(
                self._chat_model,
                self._reader,
                self._writer,
                messages,
                self._today,
                self._pending_changes,
                detect_intent=flow is None,
                flow=flow,
                beginner=beginner,
            )
            if reply.flow:
                event.action = reply.flow.intent
        return reply

    def recommend(
        self,
        messages: Sequence[ChatMessage],
        criteria: RecommendationCriteria,
        consent: bool = False,
    ) -> RecommendationResult:
        with self._tracked(consent, "recommend") as event:
            self._check_rate()
            result = recommend_routine(
                self._chat_model, self._reader, messages, criteria
            )
            if result.routine is None:
                event.outcome = "failed"
                event.error_code = "no_matching_exercises"
        routine = result.routine
        return RecommendationResult(
            result.content,
            None if routine is None else RoutineMapping.to_data(routine),
        )

    def decide_change(
        self, flow: ChatFlow, accept: bool, consent: bool = False
    ) -> ChatMessage:
        with self._tracked(consent, flow.intent) as event:
            reply = decide_change(
                self._reader, self._writer, self._today, flow, accept
            )
            if not accept:
                event.outcome = "cancelled"
            elif reply.content.startswith(NOT_APPLIED):
                event.outcome = "failed"
                event.error_code = "change_not_applied"
        return reply

    def record_rejection(
        self, action: str, error_code: str, consent: bool
    ) -> None:
        """Una petición rechazada antes de llamar al modelo."""
        if consent:
            self._telemetry.record(AgentEvent(action, "failed", error_code))

    def _check_rate(self) -> None:
        if not self._rate_limiter.allow():
            raise RateLimitedError()

    @contextmanager
    def _tracked(self, consent: bool, action: str) -> Iterator[AgentEvent]:
        event = AgentEvent(action)
        start = time.monotonic()
        try:
            yield event
        except Exception as error:
            event.outcome = "failed"
            event.error_code = _ERROR_CODES.get(type(error), "unexpected_error")
            raise
        finally:
            if consent:
                event.duration_ms = round((time.monotonic() - start) * 1000)
                self._telemetry.record(event)
