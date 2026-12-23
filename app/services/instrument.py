"""Collect stage metadata only. No prompts, generated answers or account names."""

import asyncio
import json
import os
import random
import time
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar

from httpx import ConnectError, TimeoutException
from opentelemetry import trace
from prometheus_client import Counter, Histogram
from pydantic_ai.exceptions import ModelRateLimitError

PROMPT_VERSION = "support-v4-rag"
MODEL = os.getenv("OMNICOPY_MODEL", "groq:openai/gpt-oss-20b")
EVAL = os.getenv("EVALUATOR_MODEL") or MODEL
current = ContextVar("metrics", default=None)
latency = Histogram(
    "omnicopy_model_seconds",
    "Model stage duration",
    ["stage", "status"],
    buckets=(0.1, 0.5, 1, 2, 5, 10, 20, 40, 90, 180),
)
tokens = Counter("omnicopy_model_tokens", "Reported tokens", ["stage", "direction"])
failures = defaultdict(list)
tracer = trace.get_tracer("omnicopy")
prices = json.loads(os.getenv("MODEL_PRICES_JSON") or "{}")


if not isinstance(prices, dict) or any(
    not isinstance(v, list)
    or len(v) != 2
    or any(not isinstance(rate, (float, int)) or not 0 <= rate < 1e7 for rate in v)
    for v in prices.values()
):
    raise ValueError(
        "MODEL_PRICES_JSON needs model names mapped to two nonnegative prices per million tokens"
    )


def note(**fields):
    data = current.get()
    if data is not None:
        data.update(fields)


@contextmanager
def capture():
    stats = {"prompt": PROMPT_VERSION, "calls": [], "stages": []}
    start = time.perf_counter()
    token = current.set(stats)
    try:
        yield stats
    finally:
        stats["elapsed_ms"] = round((time.perf_counter() - start) * 1000)
        costs = [c["usd"] for c in stats["calls"]]
        stats["usd"] = round(sum(costs), 8) if costs and None not in costs else None
        current.reset(token)


@contextmanager
def measured(stage, model=MODEL, attempt=1):
    start = time.perf_counter()
    usage = {}
    error = None
    with tracer.start_as_current_span(
        "ai." + stage, record_exception=False, set_status_on_exception=False
    ) as span:
        try:
            failures[model] = [t for t in failures[model] if start - t < 45]
            if len(failures[model]) >= 6:
                raise RuntimeError("Model temporarily paused")
            yield usage
        except BaseException as exc:
            error = type(exc).__name__
            if transient(exc):
                failures[model].append(time.perf_counter())
            raise
        finally:
            sec = time.perf_counter() - start
            latency.labels(stage, "error" if error else "ok").observe(sec)
            call = dict(
                stage=stage,
                model=model,
                ms=round(sec * 1000),
                error=error,
                attempt=attempt,
                usd=None,
            )
            u = usage.get("usage")
            if callable(u) and not hasattr(u, "input_tokens"):
                u = u()
            if u is not None:
                for direction in ("input", "output"):
                    count = getattr(u, direction + "_tokens", 0) or 0
                    tokens.labels(stage, direction).inc(count)
                    call[direction] = count
                call["requests"] = getattr(u, "requests", 1)
                if model in prices:
                    a, b = prices[model]
                    call["usd"] = round(
                        (a * call["input"] + b * call["output"]) / 1e6, 8
                    )
            span.set_attributes({k: v for k, v in call.items() if v is not None})
            if current.get() is not None:
                current.get()["calls"].append(call)


def transient(exc):
    return isinstance(
        exc, (ModelRateLimitError, TimeoutError, TimeoutException, ConnectError)
    ) or getattr(exc, "status_code", None) in (429, 502, 503, 504)


async def run_agent(stage, agent, prompt):
    for attempt in (1, 2):
        try:
            with measured(stage, EVAL, attempt) as record:
                result = await asyncio.wait_for(agent.run(prompt), timeout=55)
                record["usage"] = getattr(result, "usage", None)
                return result
        except Exception as exc:
            if attempt == 2 or not transient(exc) or current.get() is None:
                raise
            await asyncio.sleep(0.7 + random.random())


def configure_tracing():
    if not os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": "omnicopy"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
