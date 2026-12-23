
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from types import SimpleNamespace

import pytest

import app.services.conversation_service as conversation_service
from app.models.conversation import Conversation, ConversationMessage
from app.schemas.conversation import ChatMessageCreate


class FakeResult:
    def __init__(self, items):
        self.items = items

    def scalars(self):
        return self

    def all(self):
        return self.items


class FakeDatabase:
    def __init__(self):
        self.messages = []
        self.conversation = None
        self.commit_count = 0

    def add(self, item):
        if isinstance(item, Conversation):
            item.id = 1
            self.conversation = item

        elif isinstance(item, ConversationMessage):
            item.id = len(self.messages) + 1
            item.created_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(
                seconds=len(self.messages)
            )
            self.messages.append(item)

    async def flush(self):
        pass

    async def commit(self):
        self.commit_count += 1

    async def refresh(self, item):
        pass

    async def rollback(self):
        pass

    async def execute(self, statement):
        # Return messages newest first, like the service query.
        return FakeResult(list(reversed(self.messages)))


@pytest.mark.asyncio
async def test_chat_saves_fallback_when_ai_generation_fails(monkeypatch):
    db = FakeDatabase()

    ticket = SimpleNamespace(
        id=6,
        title="Login issue",
        description="I am unable to login",
        status="OPEN",
        priority="MEDIUM",
        resolution=None
    )

    monkeypatch.setattr(
        conversation_service,
        "get_ticket_by_id",
        AsyncMock(return_value=ticket)
    )

    ai_mock = AsyncMock(
        side_effect=RuntimeError("Simulated Groq failure")
    )

    monkeypatch.setattr(
        conversation_service.conversation_agent,
        "run",
        ai_mock
    )

    response = await conversation_service.chat_with_ticket(
        ticket_id=6,
        user_id=2,
        data=ChatMessageCreate(
            message="Can you help me fix my login issue?"
        ),
        db=db
    )

    # AI was called and failed.
    ai_mock.assert_awaited_once()

    # A fallback response was returned.
    assert "temporarily unable" in response["reply"]

    # The conversation was created.
    assert response["conversation_id"] == 1

    # Both user and assistant messages were saved.
    assert len(db.messages) == 2
    assert db.messages[0].role == "user"
    assert db.messages[1].role == "assistant"

    # The fallback was saved in the database.
    assert db.messages[1].content == response["reply"]

    # One commit for the user message and one for the fallback.
    assert db.commit_count == 2

    # Both messages appear in the returned history.
    assert len(response["messages"]) == 2
