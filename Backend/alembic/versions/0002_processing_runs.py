"""add processing run ledger

Revision ID: 0002_processing_runs
Revises: 0001_initial
Create Date: 2026-01-02 00:00:00.000000

"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0002_processing_runs"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processing_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "status IN ('succeeded', 'failed')",
            name="ck_processing_runs_status",
        ),
    )
    op.create_index(
        "ix_processing_runs_status_created_at",
        "processing_runs",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_processing_runs_document_id",
        "processing_runs",
        ["document_id"],
    )
    op.execute(
        """
        INSERT INTO processing_runs (document_id, status, created_at)
        SELECT id, 'succeeded', COALESCE(processed_at, updated_at, created_at)
        FROM documents
        WHERE status = 'ready'
        """
    )
    op.execute(
        """
        INSERT INTO processing_runs (document_id, status, error, created_at)
        SELECT id, 'failed', error, COALESCE(updated_at, created_at)
        FROM documents
        WHERE status = 'failed'
        """
    )


def downgrade() -> None:
    op.drop_index("ix_processing_runs_document_id", table_name="processing_runs")
    op.drop_index(
        "ix_processing_runs_status_created_at",
        table_name="processing_runs",
    )
    op.drop_table("processing_runs")
