"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2024-03-18 00:00:00.000000
"""

from __future__ import annotations

from datetime import datetime

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "batches",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("updated_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("batch_id", sa.String(length=32), sa.ForeignKey("batches.id"), nullable=False),
        sa.Column("filename", sa.String(), nullable=False),
        sa.Column("content_type", sa.String(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("updated_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
    )
    op.create_index("ix_documents_batch_id", "documents", ["batch_id"])
    op.create_index("ix_documents_sha256", "documents", ["sha256"])

    op.create_table(
        "schema_proposals",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("batch_id", sa.String(length=32), sa.ForeignKey("batches.id"), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, default=0.0),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("updated_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
    )
    op.create_index("ix_schema_proposals_batch_id", "schema_proposals", ["batch_id"])

    op.create_table(
        "extraction_jobs",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("batch_id", sa.String(length=32), sa.ForeignKey("batches.id"), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("schema_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("updated_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("started_at", sa.DateTime(timezone=False), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=False), nullable=True),
    )
    op.create_index("ix_extraction_jobs_batch_id", "extraction_jobs", ["batch_id"])

    op.create_table(
        "structural_maps",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("document_id", sa.String(length=32), sa.ForeignKey("documents.id"), nullable=False, unique=True),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("updated_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
    )

    op.create_table(
        "agent_outputs",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("extraction_job_id", sa.String(length=32), sa.ForeignKey("extraction_jobs.id"), nullable=False),
        sa.Column("document_id", sa.String(length=32), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("schema_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
        sa.Column("updated_at", sa.DateTime(timezone=False), nullable=False, default=datetime.utcnow),
    )
    op.create_index("ix_agent_outputs_document_id", "agent_outputs", ["document_id"])
    op.create_index("ix_agent_outputs_extraction_job_id", "agent_outputs", ["extraction_job_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_outputs_extraction_job_id", table_name="agent_outputs")
    op.drop_index("ix_agent_outputs_document_id", table_name="agent_outputs")
    op.drop_table("agent_outputs")

    op.drop_table("structural_maps")

    op.drop_index("ix_extraction_jobs_batch_id", table_name="extraction_jobs")
    op.drop_table("extraction_jobs")

    op.drop_index("ix_schema_proposals_batch_id", table_name="schema_proposals")
    op.drop_table("schema_proposals")

    op.drop_index("ix_documents_sha256", table_name="documents")
    op.drop_index("ix_documents_batch_id", table_name="documents")
    op.drop_table("documents")

    op.drop_table("batches")
