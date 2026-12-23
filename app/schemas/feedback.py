from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class FeedbackCreate(BaseModel):
    selected_suggestion: str = Field(min_length=1, max_length=5000)
    worked: bool
    comments: str | None = Field(default=None, max_length=2000)

    @field_validator("selected_suggestion")
    @classmethod
    def clean_suggestion(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Selected suggestion cannot be empty.")
        return value

    @field_validator("comments")
    @classmethod
    def clean_comments(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class FeedbackResponse(BaseModel):
    id: int
    ticket_id: int
    user_id: int
    selected_suggestion: str
    worked: bool
    comments: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
