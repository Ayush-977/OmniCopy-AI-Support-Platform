from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket


async def dashboard_stats(db: AsyncSession, user_id: int) -> dict:
    owner_filter = Ticket.created_by == user_id

    total = await db.scalar(
        select(func.count(Ticket.id)).where(owner_filter)
    )
    open_count = await db.scalar(
        select(func.count(Ticket.id)).where(
            owner_filter,
            func.upper(Ticket.status) == "OPEN",
        )
    )
    pending_count = await db.scalar(
        select(func.count(Ticket.id)).where(
            owner_filter,
            func.upper(Ticket.status).in_(("PENDING", "IN_PROGRESS", "IN PROGRESS", "WAITING")),
        )
    )
    resolved_count = await db.scalar(
        select(func.count(Ticket.id)).where(
            owner_filter,
            func.upper(Ticket.status).in_(("RESOLVED", "CLOSED")),
        )
    )

    return {
        "total_tickets": total or 0,
        "open_tickets": open_count or 0,
        "in_progress_tickets": pending_count or 0,
        "resolved_tickets": resolved_count or 0,
    }
