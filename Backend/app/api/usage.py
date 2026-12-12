from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import usage as usage_service

router = APIRouter(prefix="/v1/usage", tags=["usage"])


@router.get("/session/{session_id}")
def get_session_usage(
    session_id: uuid.UUID, db: Session = Depends(get_db)
) -> dict:
    total = usage_service.get_session_cost(db, session_id)
    return {"session_id": str(session_id), "cost_usd": float(total)}


@router.get("/workspace/{workspace_id}")
def get_workspace_usage(
    workspace_id: uuid.UUID, db: Session = Depends(get_db)
) -> dict:
    total = usage_service.get_workspace_cost(db, workspace_id)
    return {"workspace_id": str(workspace_id), "cost_usd": float(total)}


@router.get("/global")
def get_global_usage(db: Session = Depends(get_db)) -> dict:
    total = usage_service.get_global_cost(db)
    return {"cost_usd": float(total)}
