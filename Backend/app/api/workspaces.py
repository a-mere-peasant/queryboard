from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.schemas import (
    ChatSessionCreate,
    ChatSessionRead,
    DocumentRead,
    Page,
    WorkspaceCreate,
    WorkspaceDocumentAdd,
    WorkspaceRead,
)
from app.services import rag as rag_service
from app.services import workspaces as workspace_service

router = APIRouter(prefix="/v1/workspaces", tags=["workspaces"])


@router.post("", response_model=WorkspaceRead, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    db: Session = Depends(get_db),
) -> WorkspaceRead:
    return WorkspaceRead.model_validate(
        workspace_service.create_workspace(db, payload.name)
    )


@router.get("", response_model=Page[WorkspaceRead])
def list_workspaces(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> Page[WorkspaceRead]:
    rows, total = workspace_service.list_workspaces(db, limit, offset)
    return Page[WorkspaceRead](
        items=[WorkspaceRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{workspace_id}", response_model=WorkspaceRead)
def get_workspace(
    workspace_id: uuid.UUID, db: Session = Depends(get_db)
) -> WorkspaceRead:
    return WorkspaceRead.model_validate(
        workspace_service.get_workspace(db, workspace_id)
    )


@router.post(
    "/{workspace_id}/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_document(
    workspace_id: uuid.UUID,
    payload: WorkspaceDocumentAdd,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DocumentRead:
    document, created = workspace_service.add_document_to_workspace(
        db, settings, workspace_id, payload.document_id
    )
    if not created:
        response.status_code = status.HTTP_200_OK
    return DocumentRead.model_validate(document)


@router.delete(
    "/{workspace_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_document(
    workspace_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    workspace_service.remove_document_from_workspace(db, workspace_id, document_id)


@router.get("/{workspace_id}/documents", response_model=Page[DocumentRead])
def list_workspace_documents(
    workspace_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> Page[DocumentRead]:
    rows, total = workspace_service.list_workspace_documents(
        db, workspace_id, limit, offset
    )
    return Page[DocumentRead](
        items=[DocumentRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/{workspace_id}/chat-sessions",
    response_model=ChatSessionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_chat_session(
    workspace_id: uuid.UUID,
    payload: ChatSessionCreate,
    db: Session = Depends(get_db),
) -> ChatSessionRead:
    return ChatSessionRead.model_validate(
        rag_service.create_chat_session(db, workspace_id, payload.title)
    )


@router.get(
    "/{workspace_id}/chat-sessions",
    response_model=Page[ChatSessionRead],
)
def list_chat_sessions(
    workspace_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> Page[ChatSessionRead]:
    rows, total = rag_service.list_chat_sessions(db, workspace_id, limit, offset)
    return Page[ChatSessionRead](
        items=[ChatSessionRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
