import hashlib
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.base import utc_now
from app.models.platform import (
    Audit,
    Invitation,
    Membership,
    Organization,
    Shared,
    record,
)
from app.models.ticket import Ticket
from app.models.user import User
from app.services.ticket_service import (
    get_ticket_by_id,
    resolve_ticket,
    update_ticket_status,
)

router = APIRouter(prefix="/team", tags=["Teams"])


class Create(BaseModel):
    name: str = Field(min_length=2, max_length=100)


class Invite(BaseModel):
    role: Literal["AGENT", "CUSTOMER"]


class Join(BaseModel):
    code: str = Field(min_length=10, max_length=80)


class Assignment(BaseModel):
    agent_id: int | None


class Work(BaseModel):
    status: Literal["IN_PROGRESS", "PENDING", "RESOLVED"]
    resolution: str = Field(default="", max_length=10000)


async def membership(db, u, roles=None):
    m = await db.get(Membership, u.id)
    if not m or (roles and m.role not in roles):
        raise HTTPException(403, "Team role required")
    return m


async def commit(db):
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Membership or ticket changed. Refresh the workspace.")


@router.post("")
async def create(
    data: Create,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if len(data.name.strip()) < 2:
        raise HTTPException(422, "Enter a team name")
    org = Organization(name=data.name.strip())
    db.add(org)
    await db.flush()
    db.add(Membership(org_id=org.id, user_id=u.id, role="ADMIN"))
    record(db, u.id, "team.created", org_id=org.id)
    await commit(db)
    return {"id": org.id}


@router.post("/invite")
async def invite(
    data: Invite,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await membership(db, u, ["ADMIN"])
    code = secrets.token_urlsafe(30)
    db.add(
        Invitation(
            code=hashlib.sha256(code.encode()).hexdigest(),
            org_id=m.org_id,
            role=data.role,
            expires=utc_now() + timedelta(hours=24),
        )
    )
    record(db, u.id, "invited." + data.role, org_id=m.org_id)
    await db.commit()
    return {"code": code}


@router.post("/join")
async def join(
    data: Join, u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    invite = (
        await db.execute(
            delete(Invitation)
            .where(
                Invitation.code == hashlib.sha256(data.code.encode()).hexdigest(),
                Invitation.expires > utc_now(),
            )
            .returning(Invitation.org_id, Invitation.role)
        )
    ).first()
    if not invite:
        raise HTTPException(400, "Invalid or expired invitation")
    db.add(Membership(user_id=u.id, org_id=invite.org_id, role=invite.role))
    record(db, u.id, "joined." + invite.role, org_id=invite.org_id)
    await commit(db)
    return {"role": invite.role}


@router.delete("/members/{uid}")
async def remove(
    uid: int, u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    m = await membership(db, u)
    if (u.id != uid and m.role != "ADMIN") or (uid == u.id and m.role == "ADMIN"):
        raise HTTPException(403, "Cannot remove member")
    target = await db.get(Membership, uid)
    if not target or target.org_id != m.org_id or target.role == "ADMIN":
        raise HTTPException(404, "Member unavailable")
    tickets = select(Shared.ticket_id).where(Shared.org_id == m.org_id)
    await db.execute(
        update(Ticket)
        .where(
            Ticket.id.in_(tickets),
            (Ticket.assigned_to == uid) | (Ticket.created_by == uid),
        )
        .values(assigned_to=None)
    )
    await db.execute(
        delete(Shared).where(
            Shared.org_id == m.org_id,
            Shared.ticket_id.in_(select(Ticket.id).where(Ticket.created_by == uid)),
        )
    )
    await db.delete(target)
    record(db, u.id, f"member.removed.{uid}", org_id=m.org_id)
    await db.commit()
    return {"ok": True}


@router.put("/share/{tid}")
async def share(
    tid: int,
    enabled: bool,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await membership(db, u)
    ticket = await get_ticket_by_id(tid, u.id, db)
    existing = await db.get(Shared, tid)
    if enabled and not existing:
        db.add(Shared(ticket_id=tid, org_id=m.org_id))
    elif not enabled and existing:
        await db.delete(existing)
        ticket.assigned_to = None
    record(db, u.id, "ticket.shared" if enabled else "ticket.private", tid, m.org_id)
    await commit(db)
    return {"shared": enabled}


async def shared_ticket(db, m, tid):
    t = await db.scalar(
        select(Ticket)
        .join(Shared, Shared.ticket_id == Ticket.id)
        .where(Shared.org_id == m.org_id, Ticket.id == tid)
        .with_for_update()
    )
    if not t:
        raise HTTPException(404, "Ticket unavailable")
    return t


@router.put("/assign/{tid}")
async def assign(
    tid: int,
    data: Assignment,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await membership(db, u, ["ADMIN"])
    t = await shared_ticket(db, m, tid)
    if data.agent_id is not None:
        agent = await db.get(Membership, data.agent_id)
        if (
            not agent
            or agent.org_id != m.org_id
            or agent.role not in ("ADMIN", "AGENT")
        ):
            raise HTTPException(422, "Choose a team agent")
    t.assigned_to = data.agent_id
    record(db, u.id, f"assigned.{data.agent_id or 'none'}", tid, m.org_id)
    await db.commit()
    return {"assigned_to": t.assigned_to}


@router.put("/work/{tid}")
async def work(
    tid: int,
    data: Work,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await membership(db, u, ["ADMIN", "AGENT"])
    t = await shared_ticket(db, m, tid)
    if m.role != "ADMIN" and t.assigned_to != u.id:
        raise HTTPException(403, "Only the assigned agent can update this ticket")
    record(db, u.id, "work." + data.status, tid, m.org_id)
    if data.status == "RESOLVED":
        await resolve_ticket(tid, data.resolution, t.created_by, db, actor=u.id)
    else:
        await update_ticket_status(tid, data.status, t.created_by, db, actor=u.id)
        await db.commit()
    return {"status": t.status}


@router.get("")
async def team(u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    m = await db.get(Membership, u.id)
    if not m:
        return {"role": None}
    org = await db.get(Organization, m.org_id)
    queue = (
        select(
            Ticket.id,
            Ticket.title,
            Ticket.description,
            Ticket.created_by,
            Ticket.assigned_to,
            Ticket.priority,
            Ticket.status,
            Ticket.resolution,
        )
        .join(Shared, Ticket.id == Shared.ticket_id)
        .where(Shared.org_id == m.org_id)
        .order_by(Ticket.updated_at.desc())
    )
    if m.role != "ADMIN":
        allowed = Ticket.created_by == u.id
        if m.role == "AGENT":
            allowed = allowed | (Ticket.assigned_to == u.id)
        queue = queue.where(allowed)
    members = []
    audit = []
    if m.role == "ADMIN":
        members = (
            (
                await db.execute(
                    select(User.id, User.name, Membership.role)
                    .join(Membership, Membership.user_id == User.id)
                    .where(Membership.org_id == m.org_id)
                )
            )
            .mappings()
            .all()
        )
        audit = (
            (
                await db.execute(
                    select(Audit.actor, Audit.action, Audit.ticket_id, Audit.created_at)
                    .where(Audit.org_id == m.org_id)
                    .order_by(Audit.id.desc())
                    .limit(50)
                )
            )
            .mappings()
            .all()
        )
    return {
        "name": org.name,
        "role": m.role,
        "members": members,
        "queue": (await db.execute(queue)).mappings().all(),
        "audit": audit,
    }
