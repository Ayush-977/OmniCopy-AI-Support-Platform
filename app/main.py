import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.conversations import router as conversations_router
from app.api.knowledge import router as knowledge_router
from app.api.operations import router as operations
from app.api.team import router as teams
from app.api.tickets import router as ticket_router
from app.core.chroma import get_ticket_collection
from app.core.config import ai_enabled, settings
from app.core.database import engine, get_db
from app.core.limits import guard, metrics
from app.core.redis import redis_client

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.services.instrument import configure_tracing

    configure_tracing()
    yield
    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(
    title="OmniCopy API",
    description=(
        "Evidence-aware AI support ticket resolution with ticket "
        "management, historical retrieval, validation, and analytics."
    ),
    version="2.1.0",
    lifespan=lifespan,
)

app.middleware("http")(guard)
app.get("/metrics", include_in_schema=False)(metrics)
app.include_router(knowledge_router)
app.include_router(teams)
app.include_router(operations)
app.include_router(auth_router)
app.include_router(ticket_router)
app.include_router(analytics_router)
app.include_router(conversations_router)


WEB = Path(__file__).resolve().parents[1] / "web"
app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.get("/", include_in_schema=False)
async def root():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/config", tags=["Health"])
async def capabilities():
    return {
        "ai": ai_enabled(),
        "local": settings.local,
        "signup": os.getenv("ALLOW_SIGNUP", "true").lower() == "true",
    }


@app.get("/health/live", tags=["Health"])
async def liveness():
    return {"status": "alive"}


@app.get("/health/ready", tags=["Health"])
async def readiness(db: AsyncSession = Depends(get_db)):
    checks = {}

    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        logger.exception("Database readiness check failed")
        checks["database"] = "unavailable"

    if settings.local:
        if checks["database"] != "ok":
            raise HTTPException(503, detail={"status": "not_ready", "checks": checks})
        return {"status": "ready", "checks": checks}

    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception:
        logger.exception("Redis readiness check failed")
        checks["redis"] = "unavailable"

    try:
        await asyncio.to_thread(lambda: get_ticket_collection().count())
        checks["vector_store"] = "ok"
    except Exception:
        logger.exception("Vector store readiness check failed")
        checks["vector_store"] = "unavailable"

    if any(value != "ok" for value in checks.values()):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "checks": checks},
        )

    return {"status": "ready", "checks": checks}
