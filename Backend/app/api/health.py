from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait

import redis
from fastapi import APIRouter, Depends, Response, status

from app.config import Settings, get_settings
from app.db import database_is_ready
from app.schemas import HealthResponse, ReadyCheck, ReadyResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


def _postgres_check(timeout_seconds: float) -> None:
    database_is_ready(int(timeout_seconds * 1000))


def _redis_check(url: str, timeout_seconds: float) -> None:
    client = redis.Redis.from_url(
        url,
        socket_connect_timeout=timeout_seconds,
        socket_timeout=timeout_seconds,
    )
    try:
        client.ping()
    finally:
        client.close()


@router.get("/ready", response_model=ReadyResponse)
def ready(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ReadyResponse:
    timeout = settings.readiness_timeout_seconds
    checks: dict[str, Callable[[], None]] = {
        "postgres": lambda: _postgres_check(timeout),
        "redis": lambda: _redis_check(settings.redis_url, timeout),
    }
    results: dict[str, ReadyCheck] = {}
    executor = ThreadPoolExecutor(max_workers=len(checks))
    try:
        starts = {name: time.perf_counter() for name in checks}
        futures = {name: executor.submit(check) for name, check in checks.items()}
        _done, not_done = wait(futures.values(), timeout=timeout)
        for name, future in futures.items():
            latency_ms = round((time.perf_counter() - starts[name]) * 1000, 2)
            if future in not_done:
                results[name] = ReadyCheck(
                    status="error", latency_ms=latency_ms, detail="timed out"
                )
                continue
            try:
                future.result()
                results[name] = ReadyCheck(status="ok", latency_ms=latency_ms)
            except Exception as exc:
                results[name] = ReadyCheck(
                    status="error",
                    latency_ms=latency_ms,
                    detail=type(exc).__name__,
                )
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    healthy = all(check.status == "ok" for check in results.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadyResponse(status="ready" if healthy else "not_ready", checks=results)
