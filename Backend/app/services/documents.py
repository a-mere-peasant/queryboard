from __future__ import annotations

import logging
import uuid
import zipfile
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.exceptions import (
    AppError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
    ValidationAppError,
)
from app.models import Document
from app.observability import get_request_id
from app.parsers.registry import DOCX_CONTENT_TYPE, PPTX_CONTENT_TYPE
from app.schemas import DocumentStatus
from app.storage.base import Storage

logger = logging.getLogger(__name__)

MAX_OFFICE_ENTRIES = 10_000
MAX_OFFICE_UNCOMPRESSED_BYTES = 250 * 1024 * 1024
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
CONTENT_TYPE_EXTENSIONS = {
    "application/pdf": ".pdf",
    DOCX_CONTENT_TYPE: ".docx",
    PPTX_CONTENT_TYPE: ".pptx",
}


def _not_found(document_id: uuid.UUID) -> AppError:
    return AppError(
        "document_not_found",
        f"Document {document_id} does not exist",
        404,
    )


def _normalize_filename(filename: str | None) -> str:
    resolved = Path(filename or "").name.strip()
    if not resolved:
        raise ValidationAppError(
            "A filename is required",
            [{"field": "file", "message": "The uploaded file must have a filename"}],
        )
    if len(resolved) > 255:
        raise ValidationAppError(
            "Filename is too long",
            [{"field": "file", "message": "Filename must be at most 255 characters"}],
        )
    return resolved


def _normalize_content_type(content_type: str | None) -> str:
    normalized = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized not in CONTENT_TYPE_EXTENSIONS:
        raise UnsupportedMediaTypeError(
            "Only PDF, DOCX, and PPTX uploads are supported"
        )
    return normalized


def _verify_pdf_magic(stream: BinaryIO) -> None:
    header = stream.read(5)
    stream.seek(0)
    if header != b"%PDF-":
        raise UnsupportedMediaTypeError("The uploaded file is not a PDF")


def _verify_office_package(stream: BinaryIO, content_type: str) -> None:
    stream.seek(0)
    try:
        with zipfile.ZipFile(stream) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if "[Content_Types].xml" not in names:
                raise UnsupportedMediaTypeError(
                    "The uploaded Office file is not a valid OOXML package"
                )
            if content_type == DOCX_CONTENT_TYPE and "word/document.xml" not in names:
                raise UnsupportedMediaTypeError("The uploaded file is not a DOCX")
            if (
                content_type == PPTX_CONTENT_TYPE
                and "ppt/presentation.xml" not in names
            ):
                raise UnsupportedMediaTypeError("The uploaded file is not a PPTX")
            if len(entries) > MAX_OFFICE_ENTRIES:
                raise UnsupportedMediaTypeError(
                    "The Office file contains too many package entries"
                )
            uncompressed_size = sum(entry.file_size for entry in entries)
            if uncompressed_size > MAX_OFFICE_UNCOMPRESSED_BYTES:
                raise PayloadTooLargeError(
                    "The uncompressed Office file exceeds the supported size limit"
                )
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        raise UnsupportedMediaTypeError(
            "The uploaded Office file is not a valid OOXML package"
        ) from exc
    finally:
        stream.seek(0)


def _verify_file_signature(stream: BinaryIO, content_type: str) -> None:
    header = stream.read(8)
    stream.seek(0)
    if header == OLE_MAGIC:
        raise UnsupportedMediaTypeError(
            "Encrypted or legacy binary Office documents are not supported"
        )
    if content_type == "application/pdf":
        _verify_pdf_magic(stream)
    else:
        _verify_office_package(stream, content_type)


def _enqueue(document_id: uuid.UUID) -> None:
    from app.worker import process_document

    try:
        result = process_document.apply_async(
            kwargs={"document_id": str(document_id)},
            headers={
                "request_id": get_request_id(),
                "document_id": str(document_id),
            },
        )
        logger.info(
            "Enqueued document processing",
            extra={
                "details": {
                    "document_id": str(document_id),
                    "task_id": getattr(result, "id", None),
                }
            },
        )
    except Exception as exc:
        logger.exception(
            "Failed to enqueue document processing",
            extra={
                "details": {
                    "document_id": str(document_id),
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            },
        )


def _enqueue_summary(document_id: uuid.UUID) -> None:
    from app.worker import generate_document_summary

    try:
        result = generate_document_summary.apply_async(
            kwargs={"document_id": str(document_id)},
            headers={
                "request_id": get_request_id(),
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
    except Exception as exc:
        logger.exception(
            "Failed to enqueue document summary",
            extra={
                "details": {
                    "document_id": str(document_id),
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            },
        )


def summarize_document(
    session: Session,
    document_id: uuid.UUID,
) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise _not_found(document_id)
    if document.status != "ready":
        raise AppError(
            "document_not_ready",
            f"Document {document_id} is not ready for summarization",
            409,
        )
    _enqueue_summary(document_id)
    return document


def create_document(
    session: Session,
    storage: Storage,
    settings: Settings,
    stream: BinaryIO,
    filename: str | None,
    content_type: str | None,
) -> tuple[Document, bool]:
    resolved_filename = _normalize_filename(filename)
    resolved_content_type = _normalize_content_type(content_type)
    _verify_file_signature(stream, resolved_content_type)

    staged = storage.stage_stream(stream, settings.max_upload_bytes)
    existing = session.scalar(select(Document).where(Document.sha256 == staged.sha256))
    if existing is not None:
        storage.discard(staged.temp_key)
        return existing, True

    document_id = uuid.uuid4()
    extension = CONTENT_TYPE_EXTENSIONS[resolved_content_type]
    storage_key = f"documents/{document_id}{extension}"
    promoted = False
    try:
        storage.promote(staged.temp_key, storage_key)
        promoted = True
        document = Document(
            id=document_id,
            filename=resolved_filename,
            content_type=resolved_content_type,
            size_bytes=staged.size_bytes,
            sha256=staged.sha256,
            storage_backend=settings.storage_backend,
            storage_key=storage_key,
            status=DocumentStatus.uploaded.value,
        )
        session.add(document)
        session.commit()
        session.refresh(document)
    except IntegrityError:
        session.rollback()
        if promoted:
            storage.delete(storage_key)
        else:
            storage.discard(staged.temp_key)
        existing = session.scalar(
            select(Document).where(Document.sha256 == staged.sha256)
        )
        if existing is not None:
            return existing, True
        raise
    except Exception:
        session.rollback()
        if promoted:
            storage.delete(storage_key)
        else:
            storage.discard(staged.temp_key)
        raise

    _enqueue(document.id)
    return document, False


def get_document(session: Session, document_id: uuid.UUID) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise _not_found(document_id)
    return document


def list_documents(
    session: Session,
    limit: int,
    offset: int,
    status: DocumentStatus | None,
) -> tuple[list[Document], int]:
    filters = []
    if status is not None:
        filters.append(Document.status == status.value)
    total = (
        session.scalar(select(func.count()).select_from(Document).where(*filters)) or 0
    )
    rows = session.scalars(
        select(Document)
        .where(*filters)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def reprocess_document(
    session: Session,
    document_id: uuid.UUID,
) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise _not_found(document_id)

    result = session.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.status.in_(
                [DocumentStatus.failed.value, DocumentStatus.uploaded.value]
            ),
        )
        .values(status=DocumentStatus.uploaded.value, error=None, updated_at=func.now())
        .returning(Document.id)
    )
    updated_id = result.scalar_one_or_none()
    if updated_id is None:
        session.rollback()
        raise AppError(
            "reprocess_not_allowed",
            "Only failed or uploaded documents can be reprocessed",
            409,
        )
    session.commit()
    session.refresh(document)
    _enqueue(document.id)
    return document


def delete_document(session: Session, storage: Storage, document_id: uuid.UUID) -> None:
    document = session.get(Document, document_id)
    if document is None:
        raise _not_found(document_id)
    storage_key = document.storage_key
    session.delete(document)
    session.commit()
    try:
        storage.delete(storage_key)
    except Exception:
        logger.exception(
            "Failed to delete stored document object",
            extra={"document_id": str(document_id)},
        )
