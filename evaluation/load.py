"""Loopback-only HTTP load test for a disposable installation."""

import argparse
import asyncio
import json
import math
import secrets
import time
from pathlib import Path

import httpx


async def exercise(port, n, workers):
    async with httpx.AsyncClient(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=30
    ) as client:
        user = dict(
            name="Load test",
            email=secrets.token_hex(6) + "@example.com",
            password=secrets.token_urlsafe(24),
        )
        (await client.post("/auth/register", json=user)).raise_for_status()
        token = (
            (
                await client.post(
                    "/auth/login",
                    data=dict(username=user["email"], password=user["password"]),
                )
            )
            .raise_for_status()
            .json()["access_token"]
        )
        client.headers["Authorization"] = "Bearer " + token
        for i in range(10):
            (
                await client.post(
                    "/tickets",
                    json={
                        "title": f"Login timeout {i}",
                        "description": "The desktop app fails to sync.",
                    },
                )
            ).raise_for_status()
        sem = asyncio.Semaphore(workers)
        paths = ["/tickets", "/analytics/dashboard", "/operations", "/auth/me"]

        async def request(i):
            async with sem:
                start = time.perf_counter()
                try:
                    status = (await client.get(paths[i % len(paths)])).status_code
                except httpx.HTTPError:
                    status = 0
                return status, (time.perf_counter() - start) * 1000

        start = time.perf_counter()
        samples = await asyncio.gather(*(request(i) for i in range(n)))
        elapsed = time.perf_counter() - start
        timings = sorted(v for _, v in samples)
        return dict(
            requests=n,
            concurrency=workers,
            routes=paths,
            errors=sum(s != 200 for s, _ in samples),
            rps=round(n / elapsed, 2),
            **{
                f"p{p}_ms": round(timings[math.ceil(n * p / 100) - 1], 2)
                for p in (50, 95, 99)
            },
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--out", type=Path, default=Path("load.json"))
    opts = p.parse_args()
    result = asyncio.run(exercise(opts.port, 160, 8))
    print(result)
    opts.out.write_text(json.dumps(result, indent=2))
    if result["errors"]:
        raise SystemExit(1)
