from __future__ import annotations
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage

import os
import shutil
import tempfile
from collections.abc import Iterator, Callable
from io import BytesIO
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from testcontainers.core.container import DockerContainer
from testcontainers.core.waiting_utils import wait_for_logs

from alembic import command
from app.schemas import (
    LLMResponse,
    QueryRewriteResponse,
    QueryRoute,
    QueryRouteResponse,
)

BASE_DIR = Path(__file__).resolve().parents[1]
_pg: DockerContainer | None = None
_redis: DockerContainer | None = None
_storage_dir: str | None = None


class FakeEmbeddings(Embeddings):
    def _vector(self, text: str) -> list[float]:
        values = [0.0] * 1536
        for token in text.lower().split():
            index = sum(token.encode("utf-8")) % 1536
            values[index] += 1.0
        norm = sum(value * value for value in values) ** 0.5 or 1.0
        return [value / norm for value in values]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


class FakeChatModel(FakeEmbeddings):
    def __init__(self, delay: float = 0.0) -> None:
        self.delay = delay

    def invoke(self, messages: object) -> object:
        if self.delay:
            import time

            time.sleep(self.delay)

        answer = "The answer is supported by [1]."
        return {
            "raw": AIMessage(content=answer),
            "parsed": LLMResponse(content=answer, follow_ups=["What else?"]),
            "parsing_error": None,
        }

    async def astream(self, messages: object):
        if self.delay:
            import asyncio

            await asyncio.sleep(self.delay)

        answer = "The answer is supported by [1]."
        # Yield chunks that look like LLM stream chunks with .content
        chunk_type = type("Chunk", (), {"content": answer})()
        yield chunk_type


class FakeRouterModel:
    def __init__(
        self, route: QueryRoute = QueryRoute.query, reply: str | None = None
    ) -> None:
        self.route = route
        self.reply = reply

    def invoke(self, messages: object) -> object:
        return {
            "raw": AIMessage(content=""),
            "parsed": QueryRouteResponse(route=self.route, reply=self.reply),
            "parsing_error": None,
        }


class FakeRewriteModel:
    def __init__(self, query: str | None = None) -> None:
        self.query = query
        self.calls: list[object] = []

    def invoke(self, messages: object) -> object:
        self.calls.append(messages)
        latest = messages[-1]  # ty: ignore[not-subscriptable]
        content = latest.content
        if isinstance(content, str) and content.startswith("Latest question: "):
            content = content.removeprefix("Latest question: ")
        query = self.query or content
        return {
            "raw": AIMessage(content=query),
            "parsed": QueryRewriteResponse(query=query),
            "parsing_error": None,
        }


def pytest_sessionstart(session: pytest.Session) -> None:
    global _pg, _redis, _storage_dir

    _pg = (
        DockerContainer("pgvector/pgvector:0.8.0-pg16")
        .with_env("POSTGRES_USER", "app")
        .with_env("POSTGRES_PASSWORD", "app")
        .with_env("POSTGRES_DB", "queryboard")
        .with_exposed_ports(5432)
    )
    _pg.start()
    wait_for_logs(_pg, "database system is ready to accept connections", timeout=60)

    _redis = DockerContainer("redis:7.4.12-bookworm").with_exposed_ports(6379)
    _redis.start()
    wait_for_logs(_redis, "Ready to accept connections", timeout=30)

    _storage_dir = tempfile.mkdtemp(prefix="queryboard-test-")
    os.environ["DATABASE_URL"] = (
        f"postgresql+psycopg://app:app@127.0.0.1:{_pg.get_exposed_port(5432)}/queryboard"
    )
    os.environ["REDIS_URL"] = f"redis://127.0.0.1:{_redis.get_exposed_port(6379)}/0"
    os.environ["OPENAI_API_KEY"] = "test"
    os.environ["LOCAL_STORAGE_DIR"] = _storage_dir
    os.environ["STORAGE_BACKEND"] = "local"
    os.environ["MAX_UPLOAD_MB"] = "1"
    os.environ["EMBEDDING_DIM"] = "1536"
    os.environ["FTS_CONFIG"] = "english"
    os.environ["LOG_LEVEL"] = "WARNING"
    os.environ["CHAT_LOCK_TIMEOUT_SECONDS"] = "5"

    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(config, "head")


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if _redis is not None:
        _redis.stop()
    if _pg is not None:
        _pg.stop()
    if _storage_dir is not None:
        shutil.rmtree(_storage_dir, ignore_errors=True)


@pytest.fixture()
def fake_embeddings() -> FakeEmbeddings:
    return FakeEmbeddings()


@pytest.fixture()
def fake_chat_model() -> FakeChatModel:
    return FakeChatModel()


@pytest.fixture()
def fake_router_model() -> FakeRouterModel:
    return FakeRouterModel()


@pytest.fixture()
def fake_rewrite_model() -> FakeRewriteModel:
    return FakeRewriteModel()


@pytest.fixture()
def client(
    monkeypatch: pytest.MonkeyPatch,
    fake_embeddings: FakeEmbeddings,
    fake_chat_model: FakeChatModel,
    fake_router_model: FakeRouterModel,
    fake_rewrite_model: FakeRewriteModel,
) -> Iterator[TestClient]:
    from sqlalchemy import text

    from app.db import engine
    from app.embeddings import get_embeddings
    from app.llm import get_chat_model, get_rewrite_model, get_router_model
    from app.main import app
    from app.services import documents as document_service
    from app.storage.factory import get_storage

    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE processing_runs, chat_messages, chat_sessions, "
                "workspace_documents, workspace_groups, group_documents, "
                "document_groups, chunks, workspaces, documents, system_meta "
                "RESTART IDENTITY CASCADE"
            )
        )

    if _storage_dir is not None:
        shutil.rmtree(_storage_dir, ignore_errors=True)
        Path(_storage_dir).mkdir(parents=True, exist_ok=True)
    get_storage.cache_clear()

    app.dependency_overrides[get_embeddings] = lambda: fake_embeddings
    app.dependency_overrides[get_chat_model] = lambda: fake_chat_model
    app.dependency_overrides[get_router_model] = lambda: fake_router_model
    app.dependency_overrides[get_rewrite_model] = lambda: fake_rewrite_model
    monkeypatch.setattr(document_service, "_enqueue", lambda document_id: None)
    monkeypatch.setattr("app.worker.get_embeddings", lambda: fake_embeddings)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def make_pdf() -> Callable:
    def build(text: str) -> bytes:
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer)
        if text:
            pdf.drawString(72, 720, text)
        pdf.save()
        return buffer.getvalue()

    return build


@pytest.fixture()
def encrypted_pdf(make_pdf: callable) -> bytes:
    from pypdf import PdfReader, PdfWriter

    source = PdfReader(BytesIO(make_pdf("secret content")))
    writer = PdfWriter()
    writer.append(source)
    writer.encrypt("password")
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


@pytest.fixture()
def ingest(client: TestClient, make_pdf: callable) -> callable:
    def run(text: str, filename: str = "document.pdf") -> str:
        from app.worker import process_document

        response = client.post(
            "/v1/documents",
            files={"file": (filename, make_pdf(text), "application/pdf")},
        )
        assert response.status_code == 202, response.text
        document_id = response.json()["id"]
        result = process_document.apply(args=[document_id])
        assert result.status == "SUCCESS", result.result
        return document_id

    return run
