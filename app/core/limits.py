"""Fixed-window admission across workers. Local mode uses one process."""

import os
import secrets
import time

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import settings
from app.core.redis import redis_client

counters = {}


async def check(group, actor, limit):
    minute = int(time.time() // 60)
    key = f"quota:{group}:{actor}:{minute}"
    if settings.local:
        if len(counters) > 1000:
            for old in list(counters):
                if not old.endswith(":" + str(minute)):
                    counters.pop(old, None)
        n = counters[key] = counters.get(key, 0) + 1
    else:
        try:
            async with redis_client.pipeline(transaction=True) as p:
                n, _ = await p.incr(key).expire(key, 120).execute()
        except Exception:
            raise HTTPException(503, "Request limits temporarily unavailable.")
    if n > limit:
        raise HTTPException(
            429,
            "Too many requests. Try again in a minute.",
            headers={"Retry-After": "60"},
        )


async def guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/auth/") and request.method == "POST":
        try:
            await check(
                "auth",
                request.client.host if request.client else "unknown",
                int(os.getenv("AUTH_PER_MINUTE", "60" if settings.local else "20")),
            )
        except HTTPException as exc:
            return JSONResponse(
                {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.headers.get("authorization") or path.startswith("/auth"):
        response.headers["Cache-Control"] = "no-store"
    return response


async def metrics(request: Request):
    token = os.getenv("METRICS_TOKEN")
    if not token or not secrets.compare_digest(
        request.headers.get("authorization", "").encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(404)
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
