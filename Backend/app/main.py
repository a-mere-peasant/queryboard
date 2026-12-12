from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import chat, documents, groups, health, ops, usage, workspaces
from app.config import get_settings
from app.db import validate_system_meta
from app.errors import register_exception_handlers
from app.middleware import MaxUploadSizeMiddleware, RequestIdMiddleware
from app.observability import configure_logging
from app.storage.factory import get_storage


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        validate_system_meta(settings)
        get_storage()
        yield

    docs_url = "/docs" if settings.docs_enabled else None
    redoc_url = "/redoc" if settings.docs_enabled else None
    openapi_url = "/openapi.json" if settings.docs_enabled else None

    app = FastAPI(
        title="Document QueryBoard API",
        version="1.0.0",
        description=(
            "Upload PDF, DOCX, and PPTX files, organize them into workspaces, "
            "and ask grounded questions with stable citations."
        ),
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        openapi_tags=[
            {"name": "documents", "description": "Document upload and lifecycle"},
            {
                "name": "workspaces",
                "description": "Workspace and membership operations",
            },
            {"name": "chat", "description": "Grounded question answering"},
            {"name": "operations", "description": "Operational metrics"},
            {"name": "health", "description": "Liveness and readiness"},
        ],
    )
    app.state.settings = settings

    app.add_middleware(MaxUploadSizeMiddleware, max_bytes=settings.max_upload_bytes)
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)

    app.include_router(documents.router)
    app.include_router(workspaces.router)
    app.include_router(chat.router)
    app.include_router(ops.router)
    app.include_router(groups.router)
    app.include_router(usage.router)
    app.include_router(health.router)
    return app


app = create_app()
