import logging
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date

from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.services.chat import reply_to_chat
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import RecommendationCriteria
from app.services.data_model.routines import RecommendationResult
from app.services.model.chat_model import ChatModel
from app.services.model.errors import UsageStoreError
from app.services.model.metered_chat_model import MeteredChatModel
from app.services.model.pending_changes import PendingChanges
from app.services.model.routine_mapping import RoutineMapping
from app.services.model.usage_store import UsageStore
from app.services.routine_recommendation import recommend_routine
from app.services.routine_review import decide_change

_LOGGER = logging.getLogger(__name__)


class ChatService:
    """Casos de uso de la conversación."""

    def __init__(
        self,
        chat_model: ChatModel,
        reader: TrainingReader,
        writer: TrainingWriter,
        usage_store: UsageStore,
        pending_changes: PendingChanges,
        today: date,
    ) -> None:
        self._chat_model = chat_model
        self._reader = reader
        self._writer = writer
        self._usage_store = usage_store
        self._pending_changes = pending_changes
        self._today = today

    def reply(
        self,
        chat_id: str,
        messages: Sequence[ChatMessage],
        flow: ChatFlow | None,
    ) -> ChatMessage:
        """Responde al último mensaje; sin flujo abierto detecta la intención."""
        with self._metered(chat_id) as model:
            return reply_to_chat(
                model,
                self._reader,
                self._writer,
                messages,
                self._today,
                self._pending_changes,
                detect_intent=flow is None,
                flow=flow,
            )

    def recommend(
        self,
        chat_id: str,
        messages: Sequence[ChatMessage],
        criteria: RecommendationCriteria,
    ) -> RecommendationResult:
        with self._metered(chat_id) as model:
            result = recommend_routine(model, self._reader, messages, criteria)
        routine = result.routine
        return RecommendationResult(
            result.content,
            None if routine is None else RoutineMapping.to_data(routine),
        )

    def decide_change(self, flow: ChatFlow, accept: bool) -> ChatMessage:
        return decide_change(
            self._reader, self._writer, self._today, flow, accept
        )

    @contextmanager
    def _metered(self, chat_id: str) -> Iterator[MeteredChatModel]:
        model = MeteredChatModel(self._chat_model)
        try:
            yield model
        finally:
            self._record_usage(chat_id, model)

    def _record_usage(self, chat_id: str, model: MeteredChatModel) -> None:
        # El consumo se guarda aunque la respuesta falle a medias, pero medirlo
        # no puede tumbar el chat. Solo se registra el tipo de error, sin texto.
        if model.usage.calls == 0:
            return
        try:
            self._usage_store.record(chat_id, model.usage)
        except UsageStoreError as error:
            _LOGGER.warning(
                "No se pudo guardar el consumo de tokens: %s",
                type(error.__cause__).__name__,
            )
