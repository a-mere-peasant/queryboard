"""add document summary

Revision ID: 0003_document_summary
Revises: 0002_processing_runs
Create Date: 2026-01-03 00:00:00.000000

"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003_document_summary"
down_revision = "0002_processing_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("summary", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "summary")
