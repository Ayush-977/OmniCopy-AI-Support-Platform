
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User

from app.schemas.conversation import ConversationHistoryResponse

from app.services.conversation_service import (
    get_conversation_history
)


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"]
)


@router.get(
    "/{conversation_id}",
    response_model=ConversationHistoryResponse
)
async def get_conversation(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        return await get_conversation_history(
            conversation_id,
            current_user.id,
            db
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc
