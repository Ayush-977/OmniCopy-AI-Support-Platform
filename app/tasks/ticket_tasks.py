import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import settings
from app.models.ticket import Ticket
from app.services.vector_service import index_ticket

logger = logging.getLogger(__name__)


async def process_ticket_async(ticket_id: int):

    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)

    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with SessionLocal() as db:
            result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))

            ticket = result.scalar_one_or_none()

            if ticket is None:
                return "Ticket not found"

            # Priority was classified at creation. Never overwrite a manual edit.
            await asyncio.to_thread(index_ticket, ticket)

            return {
                "ticket_id": ticket.id,
                "priority": ticket.priority,
                "message": "Ticket processed successfully",
            }

    except Exception:
        logger.exception("Failed to process ticket %s", ticket_id)
        raise

    finally:
        await engine.dispose()


@celery_app.task(name="app.tasks.ticket_tasks.process_ticket")
def process_ticket(ticket_id: int):
    return asyncio.run(process_ticket_async(ticket_id))


async def generate_async(rid):
    from sqlalchemy import update

    from app.models.platform import Run
    from app.services.runs import execute

    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            claim = await db.execute(
                update(Run)
                .where(Run.id == rid, Run.state == "queued")
                .values(state="running")
                .returning(Run.ticket_id, Run.owner)
            )
            row = claim.first()
            if not row:
                return
            await db.commit()
            ticket = await db.get(Ticket, row.ticket_id)
            if ticket and ticket.created_by == row.owner:
                await execute(db, ticket, rid)
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.tasks.ticket_tasks.generate", ignore_result=True, time_limit=420
)
def generate(rid):
    # Keep provider connections on a stable event loop across prefork tasks.
    global _runner
    if "_runner" not in globals():
        _runner = asyncio.Runner()
    _runner.run(generate_async(rid))
