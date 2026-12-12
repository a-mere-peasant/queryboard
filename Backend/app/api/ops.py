from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import OpsStatsResponse
from app.services.ops import get_ops_stats

router = APIRouter(prefix="/v1/ops", tags=["operations"])


@router.get("/stats", response_model=OpsStatsResponse)
def stats(db: Session = Depends(get_db)) -> OpsStatsResponse:
    return get_ops_stats(db)
