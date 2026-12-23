from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import TicketFeedback
from app.models.ticket import Ticket


async def get_feedback_analytics(
    db: AsyncSession,
    user_id: int,
) -> dict:
    base_query = (
        select(func.count(TicketFeedback.id))
        .select_from(TicketFeedback)
        .join(Ticket, Ticket.id == TicketFeedback.ticket_id)
        .where(Ticket.created_by == user_id)
    )

    total = await db.scalar(base_query) or 0
    successful = await db.scalar(
        base_query.where(TicketFeedback.worked.is_(True))
    ) or 0
    failed = await db.scalar(
        base_query.where(TicketFeedback.worked.is_(False))
    ) or 0

    return {
        "total_feedback": total,
        "successful_feedback": successful,
        "failed_feedback": failed,
        "success_rate": round(successful / total * 100, 2) if total else 0,
    }


async def get_suggestion_performance(
    db: AsyncSession,
    user_id: int,
) -> list[dict]:
    result = await db.execute(
        select(
            TicketFeedback.selected_suggestion,
            func.count(TicketFeedback.id).label("total"),
            func.sum(
                case((TicketFeedback.worked.is_(True), 1), else_=0)
            ).label("successful"),
            func.sum(
                case((TicketFeedback.worked.is_(False), 1), else_=0)
            ).label("failed"),
        )
        .join(Ticket, Ticket.id == TicketFeedback.ticket_id)
        .where(Ticket.created_by == user_id)
        .group_by(TicketFeedback.selected_suggestion)
        .order_by(func.count(TicketFeedback.id).desc())
    )

    performance = []
    for row in result.all():
        total = row.total or 0
        successful = row.successful or 0
        performance.append(
            {
                "suggestion": row.selected_suggestion,
                "total_feedback": total,
                "successful": successful,
                "failed": row.failed or 0,
                "success_rate": (
                    round(successful / total * 100, 2) if total else 0
                ),
            }
        )

    return performance


async def get_recent_feedback_examples(
    db: AsyncSession,
    owner_id: int,
    exclude_ticket_id: int | None = None,
    ticket_ids: list[int] | None = None,
    limit: int = 10,
) -> list[dict]:
    query = (
        select(
            Ticket.title,
            Ticket.description,
            TicketFeedback.selected_suggestion,
            TicketFeedback.worked,
            TicketFeedback.comments,
        )
        .join(Ticket, Ticket.id == TicketFeedback.ticket_id)
        .where(Ticket.created_by == owner_id)
        .order_by(TicketFeedback.worked.asc(), TicketFeedback.created_at.desc())
        .limit(max(1, min(limit, 20)))
    )

    if exclude_ticket_id is not None:
        query = query.where(TicketFeedback.ticket_id != exclude_ticket_id)

    if ticket_ids is not None:
        if not ticket_ids:
            return []
        query = query.where(TicketFeedback.ticket_id.in_(ticket_ids))

    result = await db.execute(query)
    return [
        {
            "ticket_title": row.title,
            "ticket_description": row.description,
            "suggestion": row.selected_suggestion,
            "worked": row.worked,
            "comments": row.comments,
        }
        for row in result.all()
    ]
