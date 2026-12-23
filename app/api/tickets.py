import asyncio
import json
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import ai_enabled, settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.platform import Outcome, Run, record
from app.models.user import User
from app.schemas.conversation import ChatMessageCreate, ConversationSummary
from app.schemas.feedback import FeedbackCreate, FeedbackResponse
from app.schemas.ticket import (
    TicketCreate,
    TicketResolutionUpdate,
    TicketResponse,
    TicketStatusUpdate,
)
from app.services.conversation_service import (
    get_ticket_conversations,
    stream_chat_with_ticket,
)
from app.services.feedback_service import create_ticket_feedback
from app.services.instrument import capture
from app.services.priority import classify_priority
from app.services.retrieval import retrieve
from app.services.runs import execute, reserve
from app.services.ticket_service import (
    create_ticket,
    delete_ticket,
    get_ticket_by_id,
    get_tickets,
    resolve_ticket,
    update_ticket_status,
)
from app.services.vector_service import index_ticket
from app.tasks.ticket_tasks import process_ticket, process_ticket_async

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.post("", response_model=TicketResponse, status_code=201)
async def create_new_ticket(
    ticket: TicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    new_ticket = await create_ticket(ticket, current_user.id, db)

    if settings.local:
        return new_ticket

    try:
        await asyncio.to_thread(process_ticket.delay, new_ticket.id)
    except Exception:
        logger.exception("Could not queue ticket processing; trying an inline fallback")
        try:
            await process_ticket_async(new_ticket.id)
        except Exception:
            # The ticket is already safely stored in PostgreSQL. A failed
            # background/indexing task must not make creation look unsuccessful.
            logger.exception(
                "Inline ticket processing also failed for ticket %s",
                new_ticket.id,
            )

    return new_ticket


@router.get("", response_model=list[TicketResponse])
async def get_all_tickets(
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
):
    return await get_tickets(current_user.id, db)


@router.get("/search/similar")
async def search_similar(
    query: str = Query(min_length=3, max_length=2000),
    limit: int = Query(default=3, ge=1, le=10),
    status: str | None = Query(None, max_length=30),
    priority: str | None = Query(None, max_length=30),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await retrieve(
        db, query, current_user.id, limit, status=status, priority=priority
    )


@router.get("/{ticket_id}/conversations", response_model=list[ConversationSummary])
async def list_ticket_conversations(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_ticket_conversations(ticket_id, current_user.id, db)


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return await get_ticket_by_id(ticket_id, current_user.id, db)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def edit_ticket(
    ticket_id: int,
    data: TicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = await get_ticket_by_id(ticket_id, current_user.id, db)
    if (data.title, data.description) != (ticket.title, ticket.description):
        ticket.report = None
        await db.execute(delete(Outcome).where(Outcome.ticket_id == ticket_id))
    record(db, current_user.id, "ticket.edited", ticket_id)
    ticket.title = data.title
    ticket.description = data.description
    ticket.priority = data.priority or classify_priority(data.title, data.description)
    await db.commit()
    await db.refresh(ticket)
    try:
        await asyncio.to_thread(index_ticket, ticket)
    except Exception:
        logger.exception("Could not index edited ticket %s", ticket_id)
    return ticket


@router.get("/{ticket_id}/report")
async def latest_report(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = await get_ticket_by_id(ticket_id, current_user.id, db)
    await db.refresh(ticket, ["report"])
    return ticket.report


@router.patch("/{ticket_id}/status", response_model=TicketResponse)
async def update_status(
    ticket_id: int,
    data: TicketStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return await update_ticket_status(ticket_id, data.status, current_user.id, db)


@router.delete("/{ticket_id}")
async def delete_user_ticket(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return await delete_ticket(ticket_id, current_user.id, db)


def require_ai():
    if not ai_enabled():
        raise HTTPException(
            503, "Set GROQ_API_KEY in .env and restart OmniCopy to enable AI."
        )


@router.post("/{ticket_id}/suggestions")
async def get_ai_ticket_suggestions(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = await get_ticket_by_id(ticket_id, current_user.id, db)

    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    require_ai()
    rid = await reserve(db, ticket)
    queue = asyncio.Queue()

    # Send partial AI-generated suggestions
    async def send_partial(snapshot: str):
        if snapshot:
            await queue.put(("suggestion_snapshot", {"snapshot": snapshot}))

    # Send AI pipeline progress updates
    async def send_progress(stage: str, message: str):
        await queue.put(("progress", {"stage": stage, "message": message}))

    async def generate():
        try:
            result = await execute(db, ticket, rid, send_partial, send_progress)
            await queue.put(("complete", result))

        except HTTPException as exc:
            await queue.put(
                (
                    "error",
                    {
                        "detail": exc.detail,
                        "status_code": exc.status_code,
                    },
                )
            )
        except Exception:
            logger.exception("Streaming suggestion generation failed")
            await queue.put(
                (
                    "error",
                    {
                        "detail": "Suggestion generation failed. Check the API logs.",
                        "status_code": 500,
                    },
                )
            )

        finally:
            await queue.put((None, None))

    async def event_stream():
        task = asyncio.create_task(generate())

        try:
            while True:
                try:
                    event, data = await asyncio.wait_for(queue.get(), timeout=15)

                except asyncio.TimeoutError:
                    # Keep the connection alive while AI processing continues.
                    yield ": keep-alive\n\n"
                    continue

                if event is None:
                    break

                yield (f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n")

        finally:
            if not task.done():
                task.cancel()

            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{ticket_id}/chat")
async def chat_with_support_ticket(
    ticket_id: int,
    data: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ai()
    # Validate ownership before the streaming response commits to HTTP 200.
    await get_ticket_by_id(ticket_id, current_user.id, db)

    async def event_stream():

        try:
            with capture() as stats:
                async for event, payload in stream_chat_with_ticket(
                    ticket_id, current_user.id, data, db
                ):
                    yield (
                        f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"
                    )
            db.add(
                Run(
                    id=uuid4().hex,
                    ticket_id=ticket_id,
                    owner=current_user.id,
                    state="failed"
                    if any(c["error"] for c in stats["calls"])
                    else "complete",
                    stage="Chat",
                    stats=stats,
                )
            )
            await db.commit()
        except ValueError as exc:
            yield (f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n")

        except Exception:
            logger.exception("Chat streaming failed for ticket %s", ticket_id)

            yield (
                "event: error\n"
                f"data: {json.dumps({'detail': 'Chat streaming failed.'})}\n\n"
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{ticket_id}/resolve", response_model=TicketResponse)
async def resolve_user_ticket(
    ticket_id: int,
    data: TicketResolutionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await resolve_ticket(ticket_id, data.resolution, current_user.id, db)


@router.post("/{ticket_id}/feedback", response_model=FeedbackResponse)
async def submit_ticket_feedback(
    ticket_id: int,
    data: FeedbackCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await create_ticket_feedback(ticket_id, current_user.id, data, db)
