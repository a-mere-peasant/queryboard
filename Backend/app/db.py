from __future__ import annotations

from collections.abc import Iterator

from pgvector.psycopg import register_vector
from sqlalchemy import create_engine, event, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker
from psycopg import Connection

from app.config import Settings, get_settings
from app.models import SystemMeta

_settings = get_settings()

engine = create_engine(
    _settings.database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": max(1, int(_settings.readiness_timeout_seconds))},
)


@event.listens_for(engine, "connect")
def register_vector_types(dbapi_connection: object, connection_record: object) -> None:
    assert isinstance(dbapi_connection, Connection)
    register_vector(dbapi_connection)


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def validate_system_meta(settings: Settings) -> None:
    with SessionLocal() as session:
        statement = (
            insert(SystemMeta)
            .values(
                id=1,
                embedding_model=settings.embedding_model,
                embedding_dim=settings.embedding_dim,
                fts_config=settings.fts_config,
            )
            .on_conflict_do_nothing(index_elements=[SystemMeta.id])
        )
        session.execute(statement)
        session.commit()
        record = session.get(SystemMeta, 1)
        if record is None:
            raise RuntimeError("system_meta row could not be initialized")
        if record.embedding_model != settings.embedding_model:
            raise RuntimeError(
                "Embedding model mismatch: "
                f"database has {record.embedding_model!r}, configuration has "
                f"{settings.embedding_model!r}"
            )
        if record.embedding_dim != settings.embedding_dim:
            raise RuntimeError(
                "Embedding dimension mismatch: "
                f"database has {record.embedding_dim}, configuration has "
                f"{settings.embedding_dim}"
            )
        if record.fts_config != settings.fts_config:
            raise RuntimeError(
                "Full-text configuration mismatch: "
                f"database has {record.fts_config!r}, configuration has "
                f"{settings.fts_config!r}"
            )


def database_is_ready(timeout_ms: int) -> None:
    with engine.begin() as connection:
        connection.execute(text(f"SET LOCAL statement_timeout = {timeout_ms}"))
        connection.execute(text("SELECT 1"))
