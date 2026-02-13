"""Add schema-aware extraction metadata tables and batch extraction mode column."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0006_schema_aware_metadata"
down_revision = "0005_workflow_outputs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    extraction_mode = sa.Enum(
        "heuristic",
        "llm_only",
        "hybrid",
        "schema_aware",
        name="extractionmode",
    )
    extraction_mode.create(op.get_bind(), checkfirst=True)

    op.add_column(
        "batches",
        sa.Column(
            "extraction_mode",
            extraction_mode,
            nullable=False,
            server_default="hybrid",
        ),
    )

    op.create_table(
        "document_classifications",
        sa.Column("id", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("extraction_job_id", sa.String(length=32), sa.ForeignKey("extraction_jobs.id"), nullable=False),
        sa.Column("document_id", sa.String(length=32), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("classification_method", sa.String(length=32), nullable=False),
        sa.Column("matched_pattern", sa.String(length=255), nullable=True),
        sa.Column("matched_indicators", sa.JSON(), nullable=True),
        sa.Column("schemas_applied", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_document_classifications_extraction_job_id",
        "document_classifications",
        ["extraction_job_id"],
    )
    op.create_index(
        "ix_document_classifications_document_id",
        "document_classifications",
        ["document_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_document_classifications_document_id", table_name="document_classifications")
    op.drop_index("ix_document_classifications_extraction_job_id", table_name="document_classifications")
    op.drop_table("document_classifications")

    op.drop_column("batches", "extraction_mode")

    extraction_mode = postgresql.ENUM(
        "heuristic",
        "llm_only",
        "hybrid",
        "schema_aware",
        name="extractionmode",
    )
    extraction_mode.drop(op.get_bind(), checkfirst=True)
