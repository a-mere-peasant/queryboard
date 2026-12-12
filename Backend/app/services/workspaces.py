from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.exceptions import AppError, ValidationAppError
from app.models import Document, Workspace, WorkspaceDocument


def _workspace_not_found(workspace_id: uuid.UUID) -> AppError:
    return AppError("workspace_not_found", f"Workspace {workspace_id} does not exist", 404)


def _document_not_found(document_id: uuid.UUID) -> AppError:
    return AppError("document_not_found", f"Document {document_id} does not exist", 404)


def create_workspace(session: Session, name: str) -> Workspace:
    resolved = name.strip()
    if not 1 <= len(resolved) <= 255:
        raise ValidationAppError(
            "Workspace name must contain between 1 and 255 characters",
            [{"field": "name", "message": "Length must be between 1 and 255"}],
        )
    workspace = Workspace(name=resolved)
    session.add(workspace)
    session.commit()
    session.refresh(workspace)
    return workspace


def get_workspace(session: Session, workspace_id: uuid.UUID) -> Workspace:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise _workspace_not_found(workspace_id)
    return workspace


def list_workspaces(
    session: Session, limit: int, offset: int
) -> tuple[list[Workspace], int]:
    total = session.scalar(select(func.count()).select_from(Workspace)) or 0
    rows = session.scalars(
        select(Workspace)
        .order_by(Workspace.created_at.desc(), Workspace.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def add_document_to_workspace(
    session: Session,
    settings: Settings,
    workspace_id: uuid.UUID,
    document_id: uuid.UUID,
) -> tuple[Document, bool]:
    workspace = session.scalar(
        select(Workspace).where(Workspace.id == workspace_id).with_for_update()
    )
    if workspace is None:
        raise _workspace_not_found(workspace_id)

    document = session.get(Document, document_id)
    if document is None:
        raise _document_not_found(document_id)

    existing = session.get(WorkspaceDocument, (workspace_id, document_id))
    if existing is not None:
        session.rollback()
        return document, False

    count = (
        session.scalar(
            select(func.count())
            .select_from(WorkspaceDocument)
            .where(WorkspaceDocument.workspace_id == workspace_id)
        )
        or 0
    )
    if count >= settings.max_documents_per_workspace:
        session.rollback()
        raise AppError(
            "workspace_document_limit_reached",
            "The workspace has reached its document limit",
            409,
        )

    session.add(WorkspaceDocument(workspace_id=workspace_id, document_id=document_id))
    session.commit()
    return document, True


def remove_document_from_workspace(
    session: Session,
    workspace_id: uuid.UUID,
    document_id: uuid.UUID,
) -> None:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise _workspace_not_found(workspace_id)
    session.execute(
        delete(WorkspaceDocument).where(
            WorkspaceDocument.workspace_id == workspace_id,
            WorkspaceDocument.document_id == document_id,
        )
    )
    session.commit()


def list_workspace_documents(
    session: Session,
    workspace_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[Document], int]:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise _workspace_not_found(workspace_id)

    total = (
        session.scalar(
            select(func.count())
            .select_from(WorkspaceDocument)
            .where(WorkspaceDocument.workspace_id == workspace_id)
        )
        or 0
    )
    rows = session.scalars(
        select(Document)
        .join(WorkspaceDocument, WorkspaceDocument.document_id == Document.id)
        .where(WorkspaceDocument.workspace_id == workspace_id)
        .order_by(WorkspaceDocument.created_at.desc(), Document.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total
