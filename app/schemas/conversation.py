
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ChatMessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    conversation_id: int | None = Field(default=None, gt=0)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Message cannot be empty")

        return value


class ChatMessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    conversation_id: int
    reply: str
    messages: list[ChatMessageResponse]


class ConversationSummary(BaseModel):
    id: int
    ticket_id: int
    title: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationHistoryResponse(BaseModel):
    id: int
    ticket_id: int
    title: str | None
    created_at: datetime
    messages: list[ChatMessageResponse]
