from __future__ import annotations

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import AppError
from app.models import Document, DocumentGroup, GroupDocument, Workspace, WorkspaceGroup

logger = logging.getLogger(__name__)


def _group_not_found(group_id: uuid.UUID) -> AppError:
    return AppError(
        "document_group_not_found",
        f"Document group {group_id} does not exist",
        404,
    )


def create_group(session: Session, name: str) -> DocumentGroup:
    resolved_name = name.strip()
    if not resolved_name:
        raise AppError("invalid_group_name", "Group name is required", 422)

    group = DocumentGroup(name=resolved_name)
    session.add(group)
    session.commit()
    session.refresh(group)
    return group


def get_group(session: Session, group_id: uuid.UUID) -> DocumentGroup:
    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)
    return group


def list_groups(session: Session) -> list[DocumentGroup]:
    return list(
        session.scalars(select(DocumentGroup).order_by(DocumentGroup.created_at.desc()))
    )


def delete_group(session: Session, group_id: uuid.UUID) -> None:
    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)
    session.delete(group)
    session.commit()


def add_document_to_group(
    session: Session, group_id: uuid.UUID, document_id: uuid.UUID
) -> None:
    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)

    document = session.get(Document, document_id)
    if document is None:
        raise AppError(
            "document_not_found",
            f"Document {document_id} does not exist",
            404,
        )

    existing = session.scalar(
        select(GroupDocument).where(
            GroupDocument.group_id == group_id,
            GroupDocument.document_id == document_id,
        )
    )
    if existing is not None:
        return

    session.add(GroupDocument(group_id=group_id, document_id=document_id))
    session.commit()


def remove_document_from_group(
    session: Session, group_id: uuid.UUID, document_id: uuid.UUID
) -> None:
    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)

    link = session.scalar(
        select(GroupDocument).where(
            GroupDocument.group_id == group_id,
            GroupDocument.document_id == document_id,
        )
    )
    if link is None:
        return

    session.delete(link)
    session.commit()


def list_group_documents(session: Session, group_id: uuid.UUID) -> list[Document]:
    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)

    rows = session.scalars(
        select(Document)
        .join(GroupDocument, GroupDocument.document_id == Document.id)
        .where(GroupDocument.group_id == group_id)
        .order_by(Document.created_at.desc())
    ).all()
    return list(rows)


def link_group_to_workspace(
    session: Session, workspace_id: uuid.UUID, group_id: uuid.UUID
) -> None:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise AppError(
            "workspace_not_found",
            f"Workspace {workspace_id} does not exist",
            404,
        )

    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)

    existing = session.scalar(
        select(WorkspaceGroup).where(
            WorkspaceGroup.workspace_id == workspace_id,
            WorkspaceGroup.group_id == group_id,
        )
    )
    if existing is not None:
        return

    session.add(WorkspaceGroup(workspace_id=workspace_id, group_id=group_id))
    session.commit()


def unlink_group_from_workspace(
    session: Session, workspace_id: uuid.UUID, group_id: uuid.UUID
) -> None:
    link = session.scalar(
        select(WorkspaceGroup).where(
            WorkspaceGroup.workspace_id == workspace_id,
            WorkspaceGroup.group_id == group_id,
        )
    )
    if link is None:
        return

    session.delete(link)
    session.commit()


def is_group_linked_to_workspace(
    session: Session, workspace_id: uuid.UUID, group_id: uuid.UUID
) -> bool:
    link = session.scalar(
        select(WorkspaceGroup).where(
            WorkspaceGroup.workspace_id == workspace_id,
            WorkspaceGroup.group_id == group_id,
        )
    )
    return link is not None


def get_workspace_groups_with_documents(
    session: Session, workspace_id: uuid.UUID
) -> list[tuple[DocumentGroup, list[Document]]]:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise AppError(
            "workspace_not_found",
            f"Workspace {workspace_id} does not exist",
            404,
        )

    groups = session.scalars(
        select(DocumentGroup)
        .join(WorkspaceGroup, WorkspaceGroup.group_id == DocumentGroup.id)
        .where(WorkspaceGroup.workspace_id == workspace_id)
        .order_by(DocumentGroup.created_at.desc())
    ).all()

    result: list[tuple[DocumentGroup, list[Document]]] = []
    for group in groups:
        docs = list_group_documents(session, group.id)
        result.append((group, docs))
    return result


def list_workspace_groups(session: Session, workspace_id: uuid.UUID) -> list[DocumentGroup]:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise AppError(
            "workspace_not_found",
            f"Workspace {workspace_id} does not exist",
            404,
        )

    rows = session.scalars(
        select(DocumentGroup)
        .join(WorkspaceGroup, WorkspaceGroup.group_id == DocumentGroup.id)
        .where(WorkspaceGroup.workspace_id == workspace_id)
        .order_by(DocumentGroup.created_at.desc())
    ).all()
    return list(rows)


def list_workspaces_for_group(
    session: Session, group_id: uuid.UUID
) -> list[WorkspaceGroup]:
    group = session.get(DocumentGroup, group_id)
    if group is None:
        raise _group_not_found(group_id)

    rows = session.scalars(
        select(WorkspaceGroup).where(WorkspaceGroup.group_id == group_id)
    ).all()
    return list(rows)
