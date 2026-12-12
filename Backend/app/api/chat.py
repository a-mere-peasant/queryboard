from __future__ import annotations
from langchain_core.runnables import Runnable

import json
import logging
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from sqlalchemy.orm import Session
from fastapi.responses import StreamingResponse

from app.config import Settings, get_settings
from app.db import get_db
from app.embeddings import get_embeddings
from app.llm import get_chat_model, get_rewrite_model, get_router_model
from app.schemas import (
    ChatMessageCreate,
    ChatMessageRead,
    ChatSessionRead,
    Page,
)
from app.services import rag as rag_service

ALLOWED_CHAT_MODELS = {"gpt-5", "gpt-5-mini", "gpt-5.4-mini"}

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/chat-sessions", tags=["chat"])


@router.get("/{session_id}", response_model=ChatSessionRead)
def get_chat_session(
    session_id: uuid.UUID, db: Session = Depends(get_db)
) -> ChatSessionRead:
    return ChatSessionRead.model_validate(rag_service.get_chat_session(db, session_id))


@router.get("/{session_id}/messages", response_model=Page[ChatMessageRead])
def list_messages(
    session_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> Page[ChatMessageRead]:
    rows, total = rag_service.list_messages(db, session_id, limit, offset)
    return Page[ChatMessageRead](
        items=[ChatMessageRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/{session_id}/messages")
async def create_message(
    session_id: uuid.UUID,
    payload: ChatMessageCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embeddings: Embeddings = Depends(get_embeddings),
    router_model: Runnable = Depends(get_router_model),
    rewrite_model: Runnable = Depends(get_rewrite_model),
) -> StreamingResponse:
    if payload.model not in ALLOWED_CHAT_MODELS:
        payload.model = "gpt-5"
    from app.main import app

    chat_model_override = app.dependency_overrides.get(get_chat_model)
    if chat_model_override is not None:
        chat_model = chat_model_override()
    else:
        chat_model = get_chat_model(payload.model)

    async def event_generator() -> AsyncIterator[str]:
        try:
            async for event in rag_service.answer_question_stream(
                db,
                settings,
                embeddings,
                chat_model,
                router_model,
                rewrite_model,
                session_id,
                payload.content,
                payload.model,
            ):
                if event.kind == "error":
                    yield f"event: error\ndata: {json.dumps(event.error)}\n\n"
                    return
                if event.kind == "token":
                    yield f"event: token\ndata: {json.dumps(event.delta or '')}\n\n"
                    continue
                if event.kind == "done":
                    assert event.answer is not None
                    yield f"event: done\ndata: {event.answer.model_dump_json()}\n\n"
                    continue
                data: dict[str, object] = {}
                if event.kind == "started":
                    data = {"session_id": str(session_id)}
                elif event.kind == "stage":
                    data = {"stage": event.stage}
                elif event.kind == "follow_up":
                    data = {
                        "follow_up": event.follow_up,
                        "message": event.message.model_dump(mode="json")
                        if event.message
                        else None,
                    }
                yield f"event: {event.kind}\ndata: {json.dumps(data)}\n\n"
        except Exception as exc:  # noqa: BLE001 - surface any failure as an SSE error event
            logger.exception("create_message stream failed for session %s", session_id)
            payload_error = {
                "code": "llm_error",
                "message": "The question could not be sent.",
                "status": 500,
            }
            yield f"event: error\ndata: {json.dumps(payload_error)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
