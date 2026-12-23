import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import ai_enabled, settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.base import utc_now
from app.models.platform import Audit, Outcome, Run, record
from app.models.user import User
from app.services.diagnosis import diagnosis
from app.services.runs import expire, reserve
from app.services.ticket_service import get_ticket_by_id
from app.tasks.ticket_tasks import generate

router = APIRouter(tags=["Operations"])


@router.get("/tickets/{tid}/diagnosis")
async def questions(
    tid: int, u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    t = await get_ticket_by_id(tid, u.id, db)
    return diagnosis(t.title + " " + t.description)


@router.post("/tickets/{tid}/jobs", status_code=202)
async def job(
    tid: int, u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    ticket = await get_ticket_by_id(tid, u.id, db)
    if not ai_enabled() or settings.local:
        raise HTTPException(
            503, "Background reports require a configured provider and worker."
        )
    rid = await reserve(db, ticket, True)
    try:
        await asyncio.to_thread(generate.delay, rid)
    except Exception:
        await db.execute(
            update(Run)
            .where(Run.id == rid, Run.state == "queued")
            .values(state="failed", stage="Queue unavailable")
        )
        await db.commit()
        raise HTTPException(503, "Could not queue report")
    return {"id": rid}


class Review(BaseModel):
    run_id: str
    cause: Literal["correct", "incorrect", "unknown"]
    step: int | None = Field(default=None, ge=1)
    grounded: Literal["yes", "no", "unknown"]
    unsupported: list[int] = Field(default_factory=list, max_length=7)


@router.post("/tickets/{tid}/review")
async def review(
    tid: int,
    data: Review,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = await get_ticket_by_id(tid, u.id, db)
    await db.refresh(ticket, ["report", "status", "resolution"], with_for_update=True)
    r = ticket.report or {}
    if (
        ticket.status != "RESOLVED"
        or not ticket.resolution
        or r.get("run_id") != data.run_id
    ):
        raise HTTPException(409, "Resolve the ticket and review its latest report.")
    steps = {
        s["step_number"]: s["suggestion"]["action"]
        for s in r["suggestions"]["initial_steps"]
    }
    if (data.step and data.step not in steps) or set(data.unsupported) - steps.keys():
        raise HTTPException(422, "Invalid check number")
    run = await db.get(Run, data.run_id)
    metrics = run.stats if run and run.owner == u.id else {}
    details = dict(
        **data.model_dump(),
        elapsed_ms=metrics.get("elapsed_ms"),
        usd=metrics.get("usd"),
        version=r["prompt_version"],
        rubric=r["confidence"].get("rubric", "legacy"),
        score=r["confidence"]["score"],
        level=r["confidence"]["level"],
        actual=ticket.resolution,
        suggested=steps.get(data.step),
        checks=steps,
    )
    await db.merge(
        Outcome(owner=u.id, ticket_id=tid, review=details, created_at=utc_now())
    )
    record(db, u.id, "report.reviewed", tid)
    await db.commit()
    return {"saved": True}


@router.get("/operations")
async def operations(
    u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    await expire(db, u.id)
    await db.commit()
    runs = (
        await db.scalars(
            select(Run)
            .where(Run.owner == u.id)
            .order_by(Run.created_at.desc())
            .limit(100)
        )
    ).all()
    reviews = (
        await db.scalars(
            select(Outcome)
            .where(Outcome.owner == u.id)
            .order_by(Outcome.created_at.desc())
            .limit(500)
        )
    ).all()
    audit = (
        await db.scalars(
            select(Audit).where(Audit.actor == u.id).order_by(Audit.id.desc()).limit(50)
        )
    ).all()
    return {"runs": runs, "reviews": reviews, "audit": audit}
