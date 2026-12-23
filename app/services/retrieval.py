"""The database is authoritative, including after edits and index lag."""

import asyncio
import hashlib
import json
import logging
import os

from redis.asyncio import Redis
from sqlalchemy import select

from app.core.config import settings
from app.core.redis import REDIS_URL
from app.models.ticket import Ticket
from app.services.instrument import note
from app.services.ranking import choose
from app.services.vector_service import search_resolved_tickets, search_similar_tickets


async def retrieve(db, query, owner, limit=5, exclude=None, status=None, priority=None):
    stmt = select(
        Ticket.id,
        Ticket.title,
        Ticket.description,
        Ticket.status,
        Ticket.priority,
        Ticket.resolution,
        Ticket.updated_at,
    ).where(Ticket.created_by == owner, Ticket.id != exclude)
    if status:
        stmt = stmt.where(Ticket.status == status.upper())
    if priority:
        stmt = stmt.where(Ticket.priority == priority.upper())
    records = {
        str(t.id): t
        for t in (
            await db.execute(
                stmt.order_by(Ticket.updated_at.desc(), Ticket.id.desc()).limit(1500)
            )
        )
    }
    if not records:
        return []
    docs = {k: f"{t.title}. {t.description}" for k, t in records.items()}
    mode = os.getenv("RETRIEVAL_MODE", "auto")
    key = (
        "search:v3:"
        + hashlib.sha256(
            repr(
                (
                    owner,
                    query,
                    limit,
                    mode,
                    status,
                    priority,
                    [(k, r.updated_at) for k, r in records.items()],
                )
            ).encode()
        ).hexdigest()
    )
    matches = None
    if not settings.local:
        try:
            async with Redis.from_url(
                REDIS_URL, socket_timeout=1, socket_connect_timeout=1
            ) as redis:
                cached = await redis.get(key)
                if cached:
                    matches = json.loads(cached)
        except Exception:
            logging.warning("Ranking cache unavailable")
    note(cache_hit=matches is not None)
    if matches is None:
        dense = {}
        if not settings.local:
            try:
                search = (
                    search_resolved_tickets
                    if status == "RESOLVED"
                    else search_similar_tickets
                )
                found = await asyncio.wait_for(
                    asyncio.to_thread(search, query, owner, 40, exclude), 30
                )
                dense = {
                    r["ticket_id"]: 1 - r["distance"] / 2
                    for r in found
                    if r.get("distance") is not None
                }
            except Exception:
                logging.warning("Using lexical fallback")
        try:
            matches = await asyncio.to_thread(
                choose,
                query,
                docs,
                dense,
                limit,
                mode if not settings.local else "auto",
            )
        except Exception:
            logging.warning("Reranking unavailable")
            matches = await asyncio.to_thread(
                choose, query, docs, dense, limit, "hybrid"
            )
        if dense:
            try:
                async with Redis.from_url(
                    REDIS_URL, socket_timeout=1, socket_connect_timeout=1
                ) as redis:
                    await redis.setex(key, 120, json.dumps(matches))
            except Exception:
                logging.warning("Ranking cache unavailable")
    return [
        dict(
            ticket_id=k,
            description=docs[k],
            metadata=dict(status=t.status, priority=t.priority),
            score=round(score, 4),
            resolution=t.resolution if t.status == "RESOLVED" else None,
        )
        for k, score in matches
        if (t := records.get(k))
    ]
