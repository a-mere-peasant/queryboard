from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import (
    DocumentGroupAdd,
    DocumentGroupCreate,
    DocumentGroupRead,
    DocumentGroupWithDocuments,
    DocumentRead,
    Page,
)
from app.services import groups as groups_service

router = APIRouter(prefix="/v1/groups", tags=["groups"])


@router.post("", response_model=DocumentGroupRead, status_code=201)
def create_group(payload: DocumentGroupCreate, db: Session = Depends(get_db)) -> DocumentGroupRead:
    group = groups_service.create_group(db, payload.name)
    return DocumentGroupRead.model_validate(group)


@router.get("", response_model=Page[DocumentGroupRead])
def list_groups(
    db: Session = Depends(get_db),
    limit: int = 50,
    offset: int = 0,
) -> Page[DocumentGroupRead]:
    rows = groups_service.list_groups(db)
    total = len(rows)
    items = rows[offset : offset + limit]
    return Page[DocumentGroupRead](
        items=[DocumentGroupRead.model_validate(row) for row in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{group_id}", response_model=DocumentGroupRead)
def get_group(group_id: uuid.UUID, db: Session = Depends(get_db)) -> DocumentGroupRead:
    group = groups_service.get_group(db, group_id)
    return DocumentGroupRead.model_validate(group)


@router.delete("/{group_id}", status_code=204)
def delete_group(group_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    groups_service.delete_group(db, group_id)


@router.post("/{group_id}/documents", response_model=DocumentGroupRead)
def add_document_to_group(
    group_id: uuid.UUID,
    payload: DocumentGroupAdd,
    db: Session = Depends(get_db),
) -> DocumentGroupRead:
    groups_service.add_document_to_group(db, group_id, payload.document_id)
    return DocumentGroupRead.model_validate(groups_service.get_group(db, group_id))


@router.delete("/{group_id}/documents/{document_id}", status_code=204)
def remove_document_from_group(
    group_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    groups_service.remove_document_from_group(db, group_id, document_id)


@router.get("/{group_id}/documents", response_model=list[DocumentRead])
def list_group_documents(
    group_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[DocumentRead]:
    documents = groups_service.list_group_documents(db, group_id)
    return [DocumentRead.model_validate(doc) for doc in documents]


@router.post("/{group_id}/workspace/{workspace_id}", status_code=204)
def link_group_to_workspace(
    group_id: uuid.UUID,
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    groups_service.link_group_to_workspace(db, workspace_id, group_id)


@router.delete("/{group_id}/workspace/{workspace_id}", status_code=204)
def unlink_group_from_workspace(
    group_id: uuid.UUID,
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    groups_service.unlink_group_from_workspace(db, workspace_id, group_id)


@router.get("/workspace/{workspace_id}", response_model=Page[DocumentGroupRead])
def list_workspace_groups(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
    limit: int = 50,
    offset: int = 0,
) -> Page[DocumentGroupRead]:
    rows = groups_service.list_workspace_groups(db, workspace_id)
    total = len(rows)
    items = rows[offset : offset + limit]
    return Page[DocumentGroupRead](
        items=[DocumentGroupRead.model_validate(row) for row in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/workspace/{workspace_id}/with-documents",
    response_model=list[DocumentGroupWithDocuments],
)
def list_workspace_groups_with_documents(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[DocumentGroupWithDocuments]:
    groups_with_docs = groups_service.get_workspace_groups_with_documents(
        db, workspace_id
    )
    result = []
    for group, docs in groups_with_docs:
        group_read = DocumentGroupRead.model_validate(group)
        result.append(
            DocumentGroupWithDocuments(
                **group_read.model_dump(),
                documents=[
                    DocumentRead.model_validate(doc).model_dump(mode="json")
                    for doc in docs
                ],
            )
        )
    return result


@router.get(
    "/{group_id}/workspace/{workspace_id}/linked",
    response_model=bool,
)
def is_group_linked(
    group_id: uuid.UUID,
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> bool:
    return groups_service.is_group_linked_to_workspace(
        db, workspace_id, group_id
    )


@router.get(
    "/{group_id}/workspaces",
    response_model=list[uuid.UUID],
)
def list_group_workspaces(
    group_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[uuid.UUID]:
    groups = groups_service.list_workspaces_for_group(db, group_id)
    return [g.workspace_id for g in groups]
