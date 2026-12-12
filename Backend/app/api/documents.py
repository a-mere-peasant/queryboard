from __future__ import annotations
from pydantic import Field
from typing import Annotated

import sys
import uuid

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.config import Settings, get_settings
from app.db import get_db
from app.exceptions import AppError
from app.schemas import DocumentRead, DocumentStatus, Page
from app.services import documents as document_service
from app.storage.base import Storage
from app.storage.factory import get_storage

router = APIRouter(prefix="/v1/documents", tags=["documents"])


@router.post(
    "",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
    responses={200: {"model": DocumentRead, "description": "Duplicate upload"}},
)
def upload_document(
    response: Response,
    file: Annotated[UploadFile, Field(default=File(...))],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[Storage, Depends(get_storage)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DocumentRead:
    document, duplicate = document_service.create_document(
        db,
        storage,
        settings,
        file.file,
        file.filename,
        file.content_type,
    )
    if duplicate:
        response.status_code = status.HTTP_200_OK
    response.headers["Location"] = f"/v1/documents/{document.id}"
    return DocumentRead.model_validate(document)


@router.get("", response_model=Page[DocumentRead])
def list_documents(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status_filter: DocumentStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
) -> Page[DocumentRead]:
    rows, total = document_service.list_documents(db, limit, offset, status_filter)
    return Page[DocumentRead](
        items=[DocumentRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentRead)
def get_document(document_id: uuid.UUID, db: Session = Depends(get_db)) -> DocumentRead:
    return DocumentRead.model_validate(document_service.get_document(db, document_id))


@router.get(
    "/{document_id}/file",
    response_class=FileResponse,
    responses={200: {"content": {"application/pdf": {}}}},
)
def get_document_file(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> FileResponse:
    document = document_service.get_document(db, document_id)
    if not storage.exists(document.storage_key):
        raise AppError(
            "document_file_not_found",
            f"Stored file for document {document_id} does not exist",
            404,
        )

    manager = storage.local_copy(document.storage_key)
    try:
        path = manager.__enter__()
    except FileNotFoundError as exc:
        raise AppError(
            "document_file_not_found",
            f"Stored file for document {document_id} does not exist",
            404,
        ) from exc

    try:
        return FileResponse(
            path,
            media_type=document.content_type or "application/pdf",
            filename=document.filename,
            content_disposition_type="inline",
            headers={"Cache-Control": "private, max-age=0, must-revalidate"},
            background=BackgroundTask(manager.__exit__, None, None, None),
        )
    except Exception:
        manager.__exit__(*sys.exc_info())
        raise


@router.post(
    "/{document_id}/reprocess",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def reprocess_document(
    document_id: uuid.UUID,
    response: Response,
    db: Session = Depends(get_db),
) -> DocumentRead:
    document = document_service.reprocess_document(db, document_id)
    response.headers["Location"] = f"/v1/documents/{document.id}"
    return DocumentRead.model_validate(document)


@router.post(
    "/{document_id}/summarize",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def summarize_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> DocumentRead:
    document = document_service.summarize_document(db, document_id)
    return DocumentRead.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> None:
    document_service.delete_document(db, storage, document_id)
