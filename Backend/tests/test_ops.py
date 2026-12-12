from __future__ import annotations

from collections.abc import Callable
from io import BytesIO

from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas


def test_ops_stats_empty_system(client: TestClient) -> None:
    response = client.get("/v1/ops/stats")
    assert response.status_code == 200
    payload = response.json()
    assert payload["documents"] == {
        "total": 0,
        "by_status": {
            "uploaded": 0,
            "processing": 0,
            "ready": 0,
            "failed": 0,
        },
        "total_pages": 0,
        "total_chunks": 0,
    }
    assert payload["processing_metrics"] == {
        "active_jobs": 0,
        "all_time_processed": 0,
        "all_time_failed": 0,
        "failure_rate": 0.0,
    }


def test_ops_stats_current_and_all_time(
    client: TestClient, ingest: Callable[[str], str]
) -> None:
    ready_id = ingest("A short document for operations metrics.")
    stats = client.get("/v1/ops/stats").json()
    assert stats["documents"]["total"] == 1
    assert stats["documents"]["by_status"] == {
        "uploaded": 0,
        "processing": 0,
        "ready": 1,
        "failed": 0,
    }
    assert stats["documents"]["total_pages"] == 1
    assert stats["documents"]["total_chunks"] == 1
    assert stats["processing_metrics"] == {
        "active_jobs": 0,
        "all_time_processed": 1,
        "all_time_failed": 0,
        "failure_rate": 0.0,
    }

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "This document stays queued.")
    pdf.save()
    upload = client.post(
        "/v1/documents",
        files={"file": ("queued.pdf", buffer.getvalue(), "application/pdf")},
    )
    assert upload.status_code == 202

    stats = client.get("/v1/ops/stats").json()
    assert stats["documents"]["total"] == 2
    assert stats["documents"]["by_status"]["uploaded"] == 1
    assert stats["documents"]["by_status"]["ready"] == 1
    assert stats["documents"]["total_pages"] == 1
    assert stats["documents"]["total_chunks"] == 1
    assert stats["processing_metrics"]["active_jobs"] == 1

    assert client.delete(f"/v1/documents/{ready_id}").status_code == 204
    stats = client.get("/v1/ops/stats").json()
    assert stats["documents"]["total"] == 1
    assert stats["documents"]["by_status"]["ready"] == 0
    assert stats["documents"]["total_chunks"] == 0
    assert stats["processing_metrics"]["all_time_processed"] == 1


def test_ops_stats_failed_runs(
    client: TestClient, encrypted_pdf: bytes
) -> None:
    from app.worker import process_document

    upload = client.post(
        "/v1/documents",
        files={"file": ("encrypted.pdf", encrypted_pdf, "application/pdf")},
    )
    document_id = upload.json()["id"]
    process_document.apply(args=[document_id])

    stats = client.get("/v1/ops/stats").json()
    assert stats["documents"]["by_status"]["failed"] == 1
    assert stats["documents"]["total_pages"] == 0
    assert stats["documents"]["total_chunks"] == 0
    assert stats["processing_metrics"] == {
        "active_jobs": 0,
        "all_time_processed": 0,
        "all_time_failed": 1,
        "failure_rate": 100.0,
    }

    assert client.post(f"/v1/documents/{document_id}/reprocess").status_code == 202
    process_document.apply(args=[document_id])
    stats = client.get("/v1/ops/stats").json()
    assert stats["processing_metrics"]["all_time_failed"] == 2
    assert stats["processing_metrics"]["failure_rate"] == 100.0
