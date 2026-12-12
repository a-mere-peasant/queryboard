from __future__ import annotations

import logging
import random
import time
import uuid
from typing import Any

from celery import Celery
from celery.signals import worker_process_init
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal, validate_system_meta
from app.embeddings import get_embeddings
from app.exceptions import (
    IngestionTerminalError,
    InvalidDocumentError,
    NoExtractableTextError,
)
from app.ingestion import (
    chunk_document,
    embed_chunks,
    generate_summary,
    TextChunk,
)
from app.llm import get_summary_model
from app.models import Chunk, Document, ProcessingRun
from app.observability import (
    clear_task_context,
    configure_logging,
    set_task_context,
)
from app.parsers.registry import parse_document
from app.storage.factory import get_storage

logger = logging.getLogger(__name__)

settings = get_settings()
celery_app = Celery("queryboard", broker=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
)


def _elapsed_ms(started: float) -> float:
    return round((time.monotonic() - started) * 1000, 1)


def _mark_failed(session: Session, document_id: uuid.UUID, error_code: str) -> None:
    try:
        failed_id = session.execute(
            update(Document)
            .where(
                Document.id == document_id,
                Document.status == "processing",
            )
            .values(status="failed", error=error_code, updated_at=func.now())
            .returning(Document.id)
        ).scalar_one_or_none()
        if failed_id is None:
            session.rollback()
            logger.info(
                "Did not mark document as failed because it is no longer processing",
                extra={"details": {"error_code": error_code}},
            )
            return
        session.add(
            ProcessingRun(
                document_id=document_id,
                status="failed",
                error=error_code,
            )
        )
        session.commit()
        logger.debug(
            "Marked document as failed",
            extra={"details": {"error_code": error_code}},
        )
    except Exception:
        session.rollback()
        logger.exception(
            "Failed to mark document as failed",
            extra={"details": {"error_code": error_code}},
        )


def _backoff_seconds(retry_index: int) -> float:
    return min(30.0, float(2**retry_index)) + random.uniform(0.0, 1.0)


_SUMMARY_CHUNK_LIMIT = 5


def _enqueue_summary(document_id: uuid.UUID) -> None:
    from app.worker import generate_document_summary

    try:
        result = generate_document_summary.apply_async(
            kwargs={"document_id": str(document_id)},
            headers={
                "request_id": None,
                "document_id": str(document_id),
            },
        )
        logger.info(
            "Enqueued document summary",
            extra={
                "details": {
                    "document_id": str(document_id),
                    "task_id": getattr(result, "id", None),
                }
            },
        )
    except Exception:
        logger.exception(
            "Failed to enqueue document summary",
            extra={
                "details": {
                    "document_id": str(document_id),
                }
            },
        )


def _generate_document_summary(task: Any, document_id: uuid.UUID) -> None:
    started = time.monotonic()
    with SessionLocal() as session:
        document = session.get(Document, document_id)
        if document is None:
            logger.warning(
                "Summary skipped because the document does not exist",
                extra={"details": {"elapsed_ms": _elapsed_ms(started)}},
            )
            return
        if document.status != "ready":
            logger.warning(
                "Summary skipped because the document is not ready",
                extra={
                    "details": {
                        "document_id": str(document_id),
                        "status": document.status,
                        "elapsed_ms": _elapsed_ms(started),
                    }
                },
            )
            return
        if document.summary is not None:
            logger.info(
                "Summary skipped because it already exists",
                extra={
                    "details": {
                        "document_id": str(document_id),
                        "elapsed_ms": _elapsed_ms(started),
                    }
                },
            )
            return

        chunks = (
            session.scalars(
                select(Chunk)
                .where(Chunk.document_id == document_id)
                .order_by(Chunk.chunk_index.asc())
                .limit(_SUMMARY_CHUNK_LIMIT)
            )
        ).all()
        if not chunks:
            logger.warning(
                "Summary skipped because no chunks found",
                extra={
                    "details": {
                        "document_id": str(document_id),
                        "elapsed_ms": _elapsed_ms(started),
                    }
                },
            )
            return

        chat_model = get_summary_model()
        text_chunks = [
            TextChunk(
                chunk_index=chunk.chunk_index,
                page=chunk.page,
                content=chunk.content,
            )
            for chunk in chunks
        ]
        summary = generate_summary(chat_model, text_chunks)

        session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(summary=summary, updated_at=func.now())
        )
        session.add(
            ProcessingRun(
                document_id=document_id,
                status="succeeded",
            )
        )
        session.commit()
        logger.info(
            "Document summary generated",
            extra={
                "details": {
                    "document_id": str(document_id),
                    "chunks": len(chunks),
                    "elapsed_ms": _elapsed_ms(started),
                }
            },
        )


def _process_document(task: Any, document_id: uuid.UUID) -> None:
    started = time.monotonic()
    with SessionLocal() as session:
        document = session.get(Document, document_id)
        if document is None:
            logger.warning(
                "Ingestion skipped because the document does not exist",
                extra={"details": {"elapsed_ms": _elapsed_ms(started)}},
            )
            return
        if document.status == "ready":
            logger.info(
                "Ingestion skipped because the document is already ready",
                extra={"details": {"elapsed_ms": _elapsed_ms(started)}},
            )
            return

        previous_status = document.status
        logger.info(
            "Ingestion starting",
            extra={
                "details": {
                    "filename": document.filename,
                    "content_type": document.content_type,
                    "size_bytes": document.size_bytes,
                    "status": previous_status,
                }
            },
        )

        transition = session.execute(
            update(Document)
            .where(
                Document.id == document_id,
                Document.status.in_(["uploaded", "failed"]),
            )
            .values(status="processing", error=None, updated_at=func.now())
            .returning(Document.id)
        ).scalar_one_or_none()
        if transition is None:
            session.rollback()
            logger.info(
                "Ingestion skipped because the document is not claimable",
                extra={
                    "details": {
                        "status": previous_status,
                        "elapsed_ms": _elapsed_ms(started),
                    }
                },
            )
            return
        session.commit()
        logger.info(
            "Document claimed for processing",
            extra={"details": {"previous_status": previous_status}},
        )

        document = session.get(Document, document_id)
        if document is None:
            session.rollback()
            logger.warning(
                "Document disappeared before parsing",
                extra={"details": {"elapsed_ms": _elapsed_ms(started)}},
            )
            return

        try:
            storage = get_storage()
            copy_started = time.monotonic()
            with storage.local_copy(document.storage_key) as path:
                logger.info(
                    "Document file materialized",
                    extra={
                        "details": {
                            "storage_key": document.storage_key,
                            "elapsed_ms": _elapsed_ms(copy_started),
                        }
                    },
                )
                parse_started = time.monotonic()
                parsed = parse_document(path, document.content_type)
            logger.info(
                "Document parsed",
                extra={
                    "details": {
                        "content_type": document.content_type,
                        "pages": len(parsed.pages),
                        "page_count": parsed.page_count,
                        "text_chars": sum(len(page.text) for page in parsed.pages),
                        "elapsed_ms": _elapsed_ms(parse_started),
                    }
                },
            )

            chunks = chunk_document(parsed, settings)
            if not chunks:
                raise NoExtractableTextError(
                    "The document contains no extractable text"
                )

            embeddings = get_embeddings()
            vectors = embed_chunks(chunks, embeddings, settings)

            locked = session.scalar(
                select(Document).where(Document.id == document_id).with_for_update()
            )
            if locked is None:
                session.rollback()
                logger.info(
                    "Document disappeared before finalization",
                    extra={"details": {"elapsed_ms": _elapsed_ms(started)}},
                )
                return

            logger.info(
                "Document finalization started",
                extra={
                    "details": {
                        "pages": len(parsed.pages),
                        "page_count": parsed.page_count,
                        "chunks": len(chunks),
                    }
                },
            )
            session.execute(delete(Chunk).where(Chunk.document_id == document_id))
            session.add_all(
                [
                    Chunk(
                        id=f"{document_id}:{chunk.chunk_index}",
                        document_id=document_id,
                        chunk_index=chunk.chunk_index,
                        page=chunk.page,
                        content=chunk.content,
                        embedding=vector,
                    )
                    for chunk, vector in zip(chunks, vectors)
                ]
            )
            session.execute(
                update(Document)
                .where(Document.id == document_id)
                .values(
                    status="ready",
                    error=None,
                    page_count=parsed.page_count,
                    chunk_count=len(chunks),
                    processed_at=func.now(),
                    updated_at=func.now(),
                )
            )
            session.add(
                ProcessingRun(
                    document_id=document_id,
                    status="succeeded",
                )
            )
            session.commit()
            logger.info(
                "Document processed",
                extra={
                    "outcome": "ready",
                    "details": {
                        "pages": len(parsed.pages),
                        "page_count": parsed.page_count,
                        "chunks": len(chunks),
                        "vectors": len(vectors),
                        "elapsed_ms": _elapsed_ms(started),
                    },
                },
            )
            _enqueue_summary(document_id)
        except IngestionTerminalError as exc:
            session.rollback()
            _mark_failed(session, document_id, exc.code)
            logger.warning(
                "Document ingestion failed terminally",
                extra={
                    "outcome": exc.code,
                    "details": {
                        "error_code": exc.code,
                        "error": exc.message,
                        "elapsed_ms": _elapsed_ms(started),
                    },
                },
            )
        except ValueError as exc:
            session.rollback()
            _mark_failed(session, document_id, InvalidDocumentError.code)
            logger.warning(
                "Document ingestion failed with invalid input",
                exc_info=True,
                extra={
                    "outcome": InvalidDocumentError.code,
                    "details": {
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                        "elapsed_ms": _elapsed_ms(started),
                    },
                },
            )
        except Exception as exc:
            session.rollback()
            _mark_failed(session, document_id, "ingestion_failed")
            if task.request.retries < task.max_retries:
                countdown = _backoff_seconds(task.request.retries)
                logger.warning(
                    "Transient document ingestion failure; retrying",
                    exc_info=True,
                    extra={
                        "attempt": task.request.retries + 1,
                        "outcome": "retry",
                        "details": {
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "retry_in_seconds": round(countdown, 1),
                            "elapsed_ms": _elapsed_ms(started),
                        },
                    },
                )
                raise task.retry(exc=exc, countdown=countdown)
            logger.exception(
                "Document ingestion failed after retries",
                extra={
                    "outcome": "ingestion_failed",
                    "details": {
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                        "elapsed_ms": _elapsed_ms(started),
                    },
                },
            )


@celery_app.task(
    bind=True,
    name="app.worker.process_document",
    max_retries=3,
)
def process_document(self: Any, document_id: str) -> None:
    started = time.monotonic()
    headers = self.request.headers or {}
    set_task_context(
        task_id=self.request.id,
        document_id=document_id,
        request_id=headers.get("request_id"),
    )
    logger.info(
        "Ingestion task started",
        extra={
            "details": {
                "retries": self.request.retries,
                "max_retries": self.max_retries,
            }
        },
    )
    try:
        _process_document(self, uuid.UUID(document_id))
    finally:
        logger.info(
            "Ingestion task finished",
            extra={
                "details": {
                    "retries": self.request.retries,
                    "max_retries": self.max_retries,
                    "elapsed_ms": _elapsed_ms(started),
                }
            },
        )
        clear_task_context()


@celery_app.task(
    bind=True,
    name="app.worker.generate_document_summary",
    max_retries=3,
)
def generate_document_summary(self: Any, document_id: str) -> None:
    started = time.monotonic()
    headers = self.request.headers or {}
    set_task_context(
        task_id=self.request.id,
        document_id=document_id,
        request_id=headers.get("request_id"),
    )
    logger.info(
        "Summary task started",
        extra={
            "details": {
                "retries": self.request.retries,
                "max_retries": self.max_retries,
            }
        },
    )
    try:
        _generate_document_summary(self, uuid.UUID(document_id))
    finally:
        logger.info(
            "Summary task finished",
            extra={
                "details": {
                    "retries": self.request.retries,
                    "max_retries": self.max_retries,
                    "elapsed_ms": _elapsed_ms(started),
                }
            },
        )
        clear_task_context()


@worker_process_init.connect
def initialize_worker(**kwargs: object) -> None:
    configure_logging(settings.log_level)
    validate_system_meta(settings)
