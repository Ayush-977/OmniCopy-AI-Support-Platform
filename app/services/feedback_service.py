from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import TicketFeedback
from app.models.platform import record
from app.services.ticket_service import get_ticket_by_id


async def create_ticket_feedback(ticket_id: int, user_id: int, data, db: AsyncSession):
    # Verify ticket ownership
    await get_ticket_by_id(ticket_id, user_id, db)

    feedback = TicketFeedback(
        ticket_id=ticket_id,
        user_id=user_id,
        selected_suggestion=data.selected_suggestion.strip(),
        worked=data.worked,
        comments=data.comments,
    )

    db.add(feedback)
    record(db, user_id, "feedback.added", ticket_id)

    await db.commit()
    await db.refresh(feedback)

    return feedback
