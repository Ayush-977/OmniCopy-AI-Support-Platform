from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TicketCreate(BaseModel):
    priority: Literal["URGENT", "HIGH", "MEDIUM", "LOW"] | None = None
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10, max_length=10000)

    @field_validator("title", "description", mode="before")
    @classmethod
    def trim_text(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Text required.")
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value


class TicketResponse(BaseModel):
    id: int
    title: str
    description: str
    status: str
    priority: str
    created_by: int
    assigned_to: int | None = None
    resolution: str | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None

    model_config = {"from_attributes": True}


class TicketStatusUpdate(BaseModel):
    status: str = Field(min_length=1, max_length=30)


class TicketResolutionUpdate(BaseModel):
    resolution: str = Field(min_length=1, max_length=10000)

    @field_validator("resolution")
    @classmethod
    def trim_resolution(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Resolution cannot be empty.")
        return value
