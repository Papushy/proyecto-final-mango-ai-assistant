from pydantic import BaseModel


class UsageOut(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    calls: int


class ChatUsageOut(UsageOut):
    chat_id: str
    updated_at: str


class UsageSummaryOut(UsageOut):
    chat_count: int


class UsageListOut(BaseModel):
    total: UsageSummaryOut
    chats: list[ChatUsageOut]
