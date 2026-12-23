import asyncio
import logging
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, ConversationMessage
from app.models.feedback import TicketFeedback
from app.models.platform import Outcome, Run, Shared, record
from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate
from app.services.priority import classify_priority
from app.services.vector_service import delete_ticket_index, index_ticket

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = {"OPEN", "PENDING", "IN_PROGRESS", "CLOSED"}


async def create_ticket(
    ticket: TicketCreate,
    user_id: int,
    db: AsyncSession,
) -> Ticket:
    db_ticket = Ticket(
        title=ticket.title.strip(),
        description=ticket.description.strip(),
        created_by=user_id,
        priority=ticket.priority or classify_priority(ticket.title, ticket.description),
    )
    db.add(db_ticket)
    await db.flush()
    record(db, user_id, "ticket.created", db_ticket.id)
    await db.commit()
    await db.refresh(db_ticket)
    return db_ticket


async def get_tickets(user_id: int, db: AsyncSession) -> list[Ticket]:
    result = await db.execute(
        select(Ticket)
        .where(Ticket.created_by == user_id)
        .order_by(Ticket.created_at.desc())
    )
    return result.scalars().all()


async def get_ticket_by_id(
    ticket_id: int,
    user_id: int,
    db: AsyncSession,
) -> Ticket:
    result = await db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.created_by == user_id,
        )
    )
    ticket = result.scalar_one_or_none()

    if ticket is None:
        # Avoid disclosing whether another user's ticket exists.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )

    return ticket


async def update_ticket_status(
    ticket_id: int,
    new_status: str,
    user_id: int,
    db: AsyncSession,
    actor: int | None = None,
) -> Ticket:
    normalized = new_status.strip().upper().replace(" ", "_")
    ticket = await get_ticket_by_id(ticket_id, user_id, db)

    # Allow a no-op selection of the current RESOLVED state, but do not
    # allow clients to mark an unresolved ticket resolved without a note.
    if normalized == str(ticket.status).upper():
        return ticket

    if normalized == "RESOLVED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the resolve endpoint to record a resolution.",
        )

    if normalized not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Status must be OPEN, PENDING, IN_PROGRESS, or CLOSED.",
        )

    if normalized != "CLOSED":
        ticket.resolved_at = None
    ticket.status = normalized
    if actor is None:
        record(db, user_id, "ticket." + ticket.status, ticket_id)
    await db.execute(delete(Outcome).where(Outcome.ticket_id == ticket_id))

    await db.commit()
    await db.refresh(ticket)

    try:
        await asyncio.to_thread(index_ticket, ticket)
    except Exception:
        logger.exception(
            "Ticket %s status updated, but vector indexing failed",
            ticket.id,
        )

    return ticket


async def delete_ticket(
    ticket_id: int,
    user_id: int,
    db: AsyncSession,
) -> dict:
    ticket = await get_ticket_by_id(ticket_id, user_id, db)

    conversation_ids = select(Conversation.id).where(
        Conversation.ticket_id == ticket_id
    )

    # Delete dependent rows explicitly so deletion works on databases
    # whose foreign keys do not use ON DELETE CASCADE.
    await db.execute(
        delete(ConversationMessage).where(
            ConversationMessage.conversation_id.in_(conversation_ids)
        )
    )
    await db.execute(delete(Conversation).where(Conversation.ticket_id == ticket_id))
    await db.execute(
        delete(TicketFeedback).where(TicketFeedback.ticket_id == ticket_id)
    )
    for model in (Outcome, Run, Shared):
        await db.execute(delete(model).where(model.ticket_id == ticket_id))
    record(db, user_id, "ticket.deleted", ticket_id)
    await db.delete(ticket)
    await db.commit()

    try:
        await asyncio.to_thread(delete_ticket_index, ticket_id)
    except Exception:
        logger.exception(
            "Ticket %s deleted from PostgreSQL, but vector cleanup failed",
            ticket_id,
        )

    return {"message": "Ticket deleted successfully"}


async def resolve_ticket(
    ticket_id: int,
    resolution: str,
    user_id: int,
    db: AsyncSession,
    actor: int | None = None,
) -> Ticket:
    ticket = await get_ticket_by_id(ticket_id, user_id, db)

    cleaned_resolution = resolution.strip()
    if not cleaned_resolution:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resolution cannot be empty",
        )

    ticket.resolution = cleaned_resolution
    if ticket.status != "RESOLVED" or not ticket.resolved_at:
        ticket.resolved_at = datetime.now(UTC).replace(tzinfo=None)
    ticket.status = "RESOLVED"
    if actor is None:
        record(db, user_id, "ticket." + ticket.status, ticket_id)
    await db.execute(delete(Outcome).where(Outcome.ticket_id == ticket_id))

    await db.commit()
    await db.refresh(ticket)

    try:
        await asyncio.to_thread(index_ticket, ticket)
    except Exception:
        logger.exception(
            "Ticket %s resolved, but vector indexing failed",
            ticket.id,
        )

    return ticket
