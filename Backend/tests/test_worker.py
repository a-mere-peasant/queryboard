from __future__ import annotations

import uuid
from collections.abc import Callable

from celery.exceptions import Retry
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Chunk, Document
from app.services.documents import delete_document
from app.storage.factory import get_storage
from tests.conftest import FakeEmbeddings


class FailingEmbeddings:
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("embedding provider unavailable")

    def embed_query(self, text: str) -> list[float]:
        raise RuntimeError("embedding provider unavailable")


def test_transient_failure_marks_failed_then_reprocesses(
    client: TestClient,
    make_pdf: Callable[[str], bytes],
    fake_embeddings: FakeEmbeddings,
    monkeypatch,
) -> None:
    from app.worker import process_document

    upload = client.post(
        "/v1/documents",
        files={"file": ("retry.pdf", make_pdf("retry content"), "application/pdf")},
    )
    document_id = upload.json()["id"]

    monkeypatch.setattr("app.worker.get_embeddings", lambda: FailingEmbeddings())
    try:
        process_document.apply(args=[document_id])
    except Retry:
        pass

    failed = client.get(f"/v1/documents/{document_id}").json()
    assert failed["status"] == "failed"
    assert failed["error"] == "ingestion_failed"
    failed_stats = client.get("/v1/ops/stats").json()["processing_metrics"]
    assert failed_stats["all_time_processed"] == 0
    assert failed_stats["all_time_failed"] == 4
    assert failed_stats["failure_rate"] == 100.0

    monkeypatch.setattr("app.worker.get_embeddings", lambda: fake_embeddings)
    result = process_document.apply(args=[document_id])
    assert result.status == "SUCCESS"
    ready = client.get(f"/v1/documents/{document_id}").json()
    assert ready["status"] == "ready"
    assert ready["chunk_count"] == 1
    ready_stats = client.get("/v1/ops/stats").json()["processing_metrics"]
    assert ready_stats["all_time_processed"] == 1
    assert ready_stats["all_time_failed"] == 4
    assert ready_stats["failure_rate"] == 80.0


def test_delete_race_leaves_no_orphan_chunks(
    client: TestClient,
    make_pdf: Callable[[str], bytes],
    monkeypatch,
) -> None:
    from app.worker import process_document

    upload = client.post(
        "/v1/documents",
        files={"file": ("race.pdf", make_pdf("race content"), "application/pdf")},
    )
    document_id = upload.json()["id"]
    parsed_document_id = uuid.UUID(document_id)

    def delete_then_embed(
        chunks: object, embeddings: object, settings: object
    ) -> list[list[float]]:
        with SessionLocal() as session:
            delete_document(session, get_storage(), parsed_document_id)
        return [[0.0] * 1536 for _ in chunks]

    monkeypatch.setattr("app.worker.embed_chunks", delete_then_embed)
    result = process_document.apply(args=[document_id])
    assert result.status == "SUCCESS"

    assert client.get(f"/v1/documents/{document_id}").status_code == 404
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(Chunk)) == 0
        assert session.get(Document, parsed_document_id) is None
