from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Document, ProcessingRun
from app.schemas import (
    DocumentStatusCounts,
    OpsDocumentStats,
    OpsStatsResponse,
    ProcessingMetrics,
)


def get_ops_stats(session: Session) -> OpsStatsResponse:
    document_row = session.execute(
        select(
            func.count(Document.id).label("total"),
            func.count(Document.id)
            .filter(Document.status == "uploaded")
            .label("uploaded"),
            func.count(Document.id)
            .filter(Document.status == "processing")
            .label("processing"),
            func.count(Document.id)
            .filter(Document.status == "ready")
            .label("ready"),
            func.count(Document.id)
            .filter(Document.status == "failed")
            .label("failed"),
            func.count(Document.id)
            .filter(Document.status.in_(["uploaded", "processing"]))
            .label("active_jobs"),
            func.coalesce(func.sum(Document.page_count), 0).label("total_pages"),
            func.coalesce(func.sum(Document.chunk_count), 0).label("total_chunks"),
        )
    ).one()

    run_row = session.execute(
        select(
            func.count(ProcessingRun.id)
            .filter(ProcessingRun.status == "succeeded")
            .label("processed"),
            func.count(ProcessingRun.id)
            .filter(ProcessingRun.status == "failed")
            .label("failed"),
        )
    ).one()

    processed = int(run_row.processed)
    failed = int(run_row.failed)
    attempts = processed + failed
    failure_rate = round((failed / attempts) * 100, 2) if attempts else 0.0

    return OpsStatsResponse(
        documents=OpsDocumentStats(
            total=int(document_row.total),
            by_status=DocumentStatusCounts(
                uploaded=int(document_row.uploaded),
                processing=int(document_row.processing),
                ready=int(document_row.ready),
                failed=int(document_row.failed),
            ),
            total_pages=int(document_row.total_pages),
            total_chunks=int(document_row.total_chunks),
        ),
        processing_metrics=ProcessingMetrics(
            active_jobs=int(document_row.active_jobs),
            all_time_processed=processed,
            all_time_failed=failed,
            failure_rate=failure_rate,
        ),
    )
