from __future__ import annotations

import json
import uuid
import zipfile
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.util import Inches
from sqlalchemy import select

from app.db import SessionLocal
from app.exceptions import (
    InvalidDocumentError,
    NoExtractableTextError,
    UnsupportedDocumentError,
)
from app.models import Chunk, Document
from app.parsers.docx import parse_docx
from app.parsers.pptx import parse_pptx
from app.parsers.registry import (
    DOCX_CONTENT_TYPE,
    PPTX_CONTENT_TYPE,
    parse_document,
)


def _parse_sse(response) -> list[dict[str, str]]:
    """Parse SSE events from a StreamingResponse text body."""
    events: list[dict[str, str]] = []
    for block in response.text.split("\n\n"):
        event: dict[str, str] = {}
        for line in block.split("\n"):
            if line.startswith("event:"):
                event["event"] = line[len("event:"):].strip()
            elif line.startswith("data:"):
                event["data"] = line[len("data:"):].strip()
        if event:
            events.append(event)
    return events


def _sse_done(events: list[dict[str, str]]) -> dict:
    for event in events:
        if event.get("event") == "done":
            return json.loads(event["data"])
    raise AssertionError(f"No 'done' event found in SSE events: {events}")

PPTX = PPTX_CONTENT_TYPE
DOCX = DOCX_CONTENT_TYPE


def _docx_bytes(
    paragraphs: list[str],
    table: list[list[str]] | None = None,
) -> bytes:
    document = DocxDocument()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    if table:
        rows = len(table)
        columns = len(table[0])
        docx_table = document.add_table(rows=rows, cols=columns)
        for row_index, row in enumerate(table):
            for column_index, value in enumerate(row):
                docx_table.cell(row_index, column_index).text = value
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _pptx_bytes(slides: list[dict[str, object]]) -> bytes:
    presentation = Presentation()
    for slide_data in slides:
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        top = Inches(1)
        text_frame = slide.shapes.add_textbox(
            Inches(1), top, Inches(8), Inches(2)
        ).text_frame
        text_frame.text = str(slide_data.get("title", ""))
        for paragraph in slide_data.get("body", []):
            text_frame.add_paragraph().text = str(paragraph)

        table_data = slide_data.get("table")
        if table_data:
            rows = len(table_data)
            columns = len(table_data[0])
            shape = slide.shapes.add_table(
                rows, columns, Inches(1), Inches(4), Inches(8), Inches(2)
            )
            for row_index, row in enumerate(table_data):
                for column_index, value in enumerate(row):
                    shape.table.cell(row_index, column_index).text = str(value)

        notes = slide_data.get("notes")
        if notes:
            slide.notes_slide.notes_text_frame.text = str(notes)

    buffer = BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def test_docx_parser_extracts_paragraphs_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "document.docx"
    path.write_bytes(
        _docx_bytes(
            ["Introduction", "The capital of France is Paris."],
            [["Country", "Capital"], ["France", "Paris"]],
        )
    )

    parsed = parse_document(path, DOCX)

    assert parsed.page_count == 1
    assert [page.page for page in parsed.pages] == [1]
    assert "Introduction" in parsed.pages[0].text
    assert "The capital of France is Paris." in parsed.pages[0].text
    assert "Country | Capital" in parsed.pages[0].text
    assert "France | Paris" in parsed.pages[0].text


def test_docx_parser_rejects_empty_and_invalid_files(tmp_path: Path) -> None:
    empty_path = tmp_path / "empty.docx"
    empty_path.write_bytes(_docx_bytes([]))
    with pytest.raises(NoExtractableTextError):
        parse_docx(empty_path)

    invalid_path = tmp_path / "invalid.docx"
    invalid_path.write_bytes(b"PK\x03\x04not-a-valid-package")
    with pytest.raises(InvalidDocumentError):
        parse_docx(invalid_path)


def test_pptx_parser_extracts_slides_tables_and_notes(tmp_path: Path) -> None:
    path = tmp_path / "presentation.pptx"
    path.write_bytes(
        _pptx_bytes(
            [
                {
                    "title": "Overview",
                    "body": ["Paris is the capital of France."],
                    "notes": "Mention the Eiffel Tower.",
                },
                {
                    "title": "Facts",
                    "table": [["Country", "Capital"], ["Germany", "Berlin"]],
                },
            ]
        )
    )

    parsed = parse_document(path, PPTX)

    assert parsed.page_count == 2
    assert [page.page for page in parsed.pages] == [1, 2]
    assert "Paris is the capital of France." in parsed.pages[0].text
    assert "Mention the Eiffel Tower." in parsed.pages[0].text
    assert "Germany | Berlin" in parsed.pages[1].text


def test_pptx_parser_rejects_empty_and_invalid_files(tmp_path: Path) -> None:
    presentation = Presentation()
    presentation.slides.add_slide(presentation.slide_layouts[6])
    empty_path = tmp_path / "empty.pptx"
    presentation.save(empty_path)
    with pytest.raises(NoExtractableTextError):
        parse_pptx(empty_path)

    invalid_path = tmp_path / "invalid.pptx"
    invalid_path.write_bytes(b"PK\x03\x04not-a-valid-package")
    with pytest.raises(InvalidDocumentError):
        parse_pptx(invalid_path)


def test_registry_rejects_unsupported_types(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("plain text", encoding="utf-8")
    with pytest.raises(UnsupportedDocumentError):
        parse_document(path, "text/plain")


def test_docx_upload_ingestion_and_file_serving(client: TestClient) -> None:
    from app.worker import process_document

    data = _docx_bytes(["The capital of France is Paris."])
    upload = client.post(
        "/v1/documents",
        files={"file": ("notes.docx", data, DOCX)},
    )
    assert upload.status_code == 202, upload.text
    document_id = upload.json()["id"]
    assert upload.json()["content_type"] == DOCX

    result = process_document.apply(args=[document_id])
    assert result.status == "SUCCESS", result.result
    document = client.get(f"/v1/documents/{document_id}").json()
    assert document["status"] == "ready"
    assert document["page_count"] == 1
    assert document["chunk_count"] >= 1

    with SessionLocal() as session:
        stored = session.get(Document, uuid.UUID(document_id))
        assert stored is not None
        assert stored.storage_key.endswith(".docx")

    file_response = client.get(f"/v1/documents/{document_id}/file")
    assert file_response.status_code == 200
    assert file_response.content == data
    assert file_response.headers["content-type"] == DOCX


def test_pptx_upload_ingestion_and_slide_citation(client: TestClient) -> None:
    from app.worker import process_document

    data = _pptx_bytes(
        [
            {"title": "Background", "body": ["Unrelated material."]},
            {
                "title": "France",
                "body": ["The capital of France is Paris."],
            },
        ]
    )
    upload = client.post(
        "/v1/documents",
        files={"file": ("slides.pptx", data, PPTX)},
    )
    assert upload.status_code == 202, upload.text
    document_id = upload.json()["id"]
    assert upload.json()["content_type"] == PPTX

    result = process_document.apply(args=[document_id])
    assert result.status == "SUCCESS", result.result
    document = client.get(f"/v1/documents/{document_id}").json()
    assert document["status"] == "ready"
    assert document["page_count"] == 2

    with SessionLocal() as session:
        pages = session.scalars(
            select(Chunk.page)
            .where(Chunk.document_id == uuid.UUID(document_id))
            .order_by(Chunk.chunk_index)
        ).all()
    assert set(pages) == {1, 2}

    workspace_id = client.post("/v1/workspaces", json={"name": "Slides"}).json()["id"]
    client.post(
        f"/v1/workspaces/{workspace_id}/documents",
        json={"document_id": document_id},
    )
    session_id = client.post(
        f"/v1/workspaces/{workspace_id}/chat-sessions", json={}
    ).json()["id"]
    answer = client.post(
        f"/v1/chat-sessions/{session_id}/messages",
        json={"content": "What is the capital of France?"},
    )
    assert answer.status_code == 200, answer.text
    citations = _sse_done(_parse_sse(answer))["citations"]
    assert citations
    assert citations[0]["page"] == 2


def test_office_upload_validation(client: TestClient) -> None:
    bad_docx = client.post(
        "/v1/documents",
        files={"file": ("bad.docx", b"PK\x03\x04not-a-package", DOCX)},
    )
    assert bad_docx.status_code == 415
    assert bad_docx.json()["error"]["code"] == "unsupported_media_type"

    wrong_package = BytesIO()
    with zipfile.ZipFile(wrong_package, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types />")
    wrong_docx = client.post(
        "/v1/documents",
        files={"file": ("wrong.docx", wrong_package.getvalue(), DOCX)},
    )
    assert wrong_docx.status_code == 415
    assert wrong_docx.json()["error"]["code"] == "unsupported_media_type"

    legacy = client.post(
        "/v1/documents",
        files={
            "file": (
                "legacy.ppt",
                b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1legacy",
                "application/vnd.ms-powerpoint",
            )
        },
    )
    assert legacy.status_code == 415

    encrypted = client.post(
        "/v1/documents",
        files={
            "file": (
                "encrypted.docx",
                b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1encrypted",
                DOCX,
            )
        },
    )
    assert encrypted.status_code == 415
    assert encrypted.json()["error"]["code"] == "unsupported_media_type"
