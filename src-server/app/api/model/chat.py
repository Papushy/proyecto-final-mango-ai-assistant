from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class MessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, pattern=r"\S")


Intent = Literal["recommend", "modify", "delete", "adapt"]
Weekday = Literal[
    "lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"
]


class FlowIn(BaseModel):
    intent: Intent
    day: Weekday | None = None


class FlowOut(BaseModel):
    intent: Intent
    step: Literal["confirm", "text", "popup"]
    day: Weekday | None
    days: list[Weekday]


class ChatRequest(BaseModel):
    # Sin chat_id el servidor abre un chat nuevo y devuelve su identificador.
    chat_id: UUID | None = None
    messages: list[MessageIn] = Field(min_length=1)
    # El flujo abierto. Sin él, el servidor detecta la intención del mensaje.
    flow: FlowIn | None = None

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
    chat_id: UUID
    flow: FlowOut | None = None
