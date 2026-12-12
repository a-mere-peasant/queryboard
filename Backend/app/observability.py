from __future__ import annotations

import json
import logging
import sys
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
task_id_var: ContextVar[str | None] = ContextVar("task_id", default=None)
document_id_var: ContextVar[str | None] = ContextVar("document_id", default=None)

_LOG_EXTRA_FIELDS = (
    "method",
    "path",
    "status_code",
    "duration_ms",
    "attempt",
    "outcome",
    "details",
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
            "task_id": task_id_var.get(),
            "document_id": document_id_var.get(),
        }
        for field in _LOG_EXTRA_FIELDS:
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level.upper())
    for handler in list(root.handlers):
        root.removeHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


def new_request_id() -> str:
    return uuid.uuid4().hex


def set_request_id(value: str | None) -> str:
    resolved = value or new_request_id()
    request_id_var.set(resolved)
    return resolved


def get_request_id() -> str | None:
    return request_id_var.get()


def clear_request_id() -> None:
    request_id_var.set(None)


def set_task_context(task_id: str | None, document_id: str | None, request_id: str | None) -> None:
    task_id_var.set(task_id)
    document_id_var.set(document_id)
    request_id_var.set(request_id or task_id or new_request_id())


def clear_task_context() -> None:
    task_id_var.set(None)
    document_id_var.set(None)
    request_id_var.set(None)
