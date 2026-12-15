from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_usage_store
from app.api.model.usage import ChatUsageOut, UsageListOut, UsageSummaryOut
from app.services.data_model.token_usage import ChatUsage, UsageSummary
from app.services.model.usage_store import UsageStore

router = APIRouter(prefix="/usage")


def _chat_out(item: ChatUsage) -> ChatUsageOut:
    usage = item.usage
    return ChatUsageOut(
        chat_id=item.chat_id,
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
        calls=usage.calls,
        updated_at=item.updated_at,
    )


def _summary_out(summary: UsageSummary) -> UsageSummaryOut:
    usage = summary.total
    return UsageSummaryOut(
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
        calls=usage.calls,
        chat_count=summary.chat_count,
    )


@router.get("", response_model=UsageListOut)
def list_usage(store: UsageStore = Depends(get_usage_store)):
    return UsageListOut(
        total=_summary_out(store.get_summary()),
        chats=[_chat_out(item) for item in store.get_chat_usages()],
    )


@router.get(
    "/{chat_id}",
    response_model=ChatUsageOut,
    responses={404: {"description": "El chat no tiene consumo registrado."}},
)
def get_chat_usage(chat_id: UUID, store: UsageStore = Depends(get_usage_store)):
    item = store.get_chat_usage(str(chat_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Chat sin consumo registrado.")
    return _chat_out(item)
