"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-01-01 00:00:00.000000

"""
from __future__ import annotations

import os
import re

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

_FTS_CONFIG_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


def _migration_settings() -> tuple[str, int, str]:
    model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    dimension = int(os.getenv("EMBEDDING_DIM", "1536"))
    fts_config = os.getenv("FTS_CONFIG", "english")
    if dimension != 1536:
        raise RuntimeError("EMBEDDING_DIM must be 1536 for the v1 migration")
    if not _FTS_CONFIG_PATTERN.fullmatch(fts_config):
        raise RuntimeError("FTS_CONFIG must match ^[a-z][a-z0-9_]*$")
    return model, dimension, fts_config


def upgrade() -> None:
    model, dimension, fts_config = _migration_settings()
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=255), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_backend", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("sha256", name="uq_documents_sha256"),
        sa.CheckConstraint("size_bytes >= 0", name="ck_documents_size_non_negative"),
        sa.CheckConstraint(
            "status IN ('uploaded', 'processing', 'ready', 'failed')",
            name="ck_documents_status",
        ),
        sa.CheckConstraint(
            "page_count IS NULL OR page_count >= 0",
            name="ck_documents_page_count",
        ),
        sa.CheckConstraint(
            "chunk_count IS NULL OR chunk_count >= 0",
            name="ck_documents_chunk_count",
        ),
    )
    op.execute(
        "CREATE INDEX ix_documents_status_created_at "
        "ON documents (status, created_at DESC)"
    )

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 255",
            name="ck_workspaces_name_length",
        ),
    )

    op.create_table(
        "workspace_documents",
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("workspace_id", "document_id"),
    )
    op.create_index(
        "ix_workspace_documents_document_id",
        "workspace_documents",
        ["document_id"],
    )

    op.create_table(
        "chat_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "title IS NULL OR char_length(title) BETWEEN 1 AND 255",
            name="ck_chat_sessions_title_length",
        ),
    )
    op.create_index(
        "ix_chat_sessions_workspace_created_at",
        "chat_sessions",
        ["workspace_id", "created_at"],
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"], ondelete="CASCADE"),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_role"),
    )
    op.create_index(
        "ix_chat_messages_session_created_at",
        "chat_messages",
        ["session_id", "created_at", "id"],
    )

    op.create_table(
        "chunks",
        sa.Column("id", sa.String(length=80), primary_key=True, nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(dimension), nullable=False),
        sa.Column(
            "tsv",
            postgresql.TSVECTOR(),
            sa.Computed(
                f"to_tsvector('{fts_config}'::regconfig, content)",
                persisted=True,
            ),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.CheckConstraint("chunk_index >= 0", name="ck_chunks_index_non_negative"),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_chunks_document_index"),
    )
    op.create_index("ix_chunks_document_id", "chunks", ["document_id"])
    op.create_index(
        "ix_chunks_embedding_hnsw",
        "chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index(
        "ix_chunks_tsv_gin",
        "chunks",
        ["tsv"],
        postgresql_using="gin",
    )

    op.create_table(
        "system_meta",
        sa.Column(
            "id",
            sa.SmallInteger(),
            primary_key=True,
            nullable=False,
            autoincrement=False,
        ),
        sa.Column("embedding_model", sa.Text(), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column("fts_config", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_system_meta_singleton"),
    )
    system_meta = sa.table(
        "system_meta",
        sa.column("id", sa.SmallInteger()),
        sa.column("embedding_model", sa.Text()),
        sa.column("embedding_dim", sa.Integer()),
        sa.column("fts_config", sa.Text()),
    )
    op.bulk_insert(
        system_meta,
        [
            {
                "id": 1,
                "embedding_model": model,
                "embedding_dim": dimension,
                "fts_config": fts_config,
            }
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_chunks_tsv_gin", table_name="chunks")
    op.drop_index("ix_chunks_embedding_hnsw", table_name="chunks")
    op.drop_index("ix_chunks_document_id", table_name="chunks")
    op.drop_table("chunks")
    op.drop_index("ix_chat_messages_session_created_at", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_chat_sessions_workspace_created_at", table_name="chat_sessions")
    op.drop_table("chat_sessions")
    op.drop_index("ix_workspace_documents_document_id", table_name="workspace_documents")
    op.drop_table("workspace_documents")
    op.drop_table("workspaces")
    op.drop_index("ix_documents_status_created_at", table_name="documents")
    op.drop_table("documents")
    op.drop_table("system_meta")
    op.execute("DROP EXTENSION IF EXISTS vector")
