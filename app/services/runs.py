import asyncio
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError

from app.models.base import utc_now
from app.models.platform import Outcome, Run, record
from app.models.ticket import Ticket
from app.services.ai_service import generate_ticket_suggestions
from app.services.instrument import capture


async def expire(db, owner):
    await db.execute(
        update(Run)
        .where(
            Run.owner == owner,
            Run.state.in_(["running", "queued"]),
            Run.updated_at < utc_now() - timedelta(minutes=15),
        )
        .values(state="failed", stage="Timed out")
    )


async def reserve(db, ticket, queued=False):
    await expire(db, ticket.created_by)
    run = Run(
        id=uuid4().hex,
        ticket_id=ticket.id,
        owner=ticket.created_by,
        state="queued" if queued else "running",
        stage="Preparing report",
    )
    db.add(run)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "A report is already in progress for this ticket.")
    return run.id


async def execute(db, ticket, rid, partial=None, progress=None):
    tid, owner = ticket.id, ticket.created_by
    started = time.perf_counter()

    async def step(stage, message):
        stats["stages"].append(
            {"stage": stage, "at_ms": round(1000 * (time.perf_counter() - started))}
        )
        await db.execute(update(Run).where(Run.id == rid).values(stage=message))
        await db.commit()
        if progress:
            await progress(stage, message)

    try:
        with capture() as stats:
            async with asyncio.timeout(360):
                result = await generate_ticket_suggestions(
                    ticket.title + " " + ticket.description,
                    exclude_ticket_id=tid,
                    owner_id=owner,
                    db=db,
                    on_partial=partial,
                    on_progress=step,
                )
        result.update(
            generated_at=datetime.now(UTC).isoformat(),
            run_id=rid,
            prompt_version=stats["prompt"],
        )
        stats["score"] = result["confidence"]["score"]
        stats["validation"] = result["validation"]["status"]
        saved = await db.execute(
            update(Ticket)
            .where(
                Ticket.id == tid,
                Ticket.created_by == owner,
                Ticket.title == ticket.title,
                Ticket.description == ticket.description,
            )
            .values(report=result, updated_at=Ticket.updated_at)
            .execution_options(synchronize_session=False)
        )
        if not saved.rowcount:
            raise HTTPException(
                409, "Ticket changed. Refresh and generate a new report."
            )
        await db.execute(delete(Outcome).where(Outcome.ticket_id == tid))
        await db.execute(
            update(Run)
            .where(Run.id == rid)
            .values(state="complete", stage="Report ready", stats=stats)
        )
        record(db, owner, "report.created", tid)
        await db.commit()
        return result
    except BaseException as exc:
        await db.rollback()
        stats["error"] = type(exc).__name__
        await db.execute(
            update(Run)
            .where(Run.id == rid)
            .values(state="failed", stage="Report interrupted", stats=stats)
        )
        await db.commit()
        raise
