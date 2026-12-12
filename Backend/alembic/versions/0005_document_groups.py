"""add document groups

Revision ID: 0005_document_groups
Revises: 0004_llm_usage
Create Date: 2026-01-05 00:00:00.000000

"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005_document_groups"
down_revision = "0004_llm_usage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "document_groups",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 255",
            name="ck_document_groups_name_length",
        ),
    )
    op.create_index("ix_document_groups_created_at", "document_groups", ["created_at"])

    op.create_table(
        "group_documents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["group_id"],
            ["document_groups.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_group_documents_group_id", "group_documents", ["group_id"])
    op.create_index("ix_group_documents_document_id", "group_documents", ["document_id"])

    op.create_table(
        "workspace_groups",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["group_id"],
            ["document_groups.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_workspace_groups_workspace_id", "workspace_groups", ["workspace_id"])
    op.create_index("ix_workspace_groups_group_id", "workspace_groups", ["group_id"])


def downgrade() -> None:
    op.drop_index("ix_workspace_groups_group_id", table_name="workspace_groups")
    op.drop_index("ix_workspace_groups_workspace_id", table_name="workspace_groups")
    op.drop_table("workspace_groups")
    op.drop_index("ix_group_documents_document_id", table_name="group_documents")
    op.drop_index("ix_group_documents_group_id", table_name="group_documents")
    op.drop_table("group_documents")
    op.drop_index("ix_document_groups_created_at", table_name="document_groups")
    op.drop_table("document_groups")
