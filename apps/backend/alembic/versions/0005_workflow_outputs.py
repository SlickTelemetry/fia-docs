"""Add tables for normalized outputs and schema snapshots."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0005_workflow_outputs"
down_revision = "0004_workflow_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "normalized_table_outputs",
        sa.Column("id", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("workflow_run_id", sa.String(length=32), sa.ForeignKey("workflow_runs.id"), nullable=True),
        sa.Column("document_id", sa.String(length=32), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("table_name", sa.String(length=255), nullable=False),
        sa.Column("element_id", sa.String(length=64), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("records", sa.JSON(), nullable=False),
        sa.Column("schema_data", sa.JSON(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_normalized_table_outputs_document_id",
        "normalized_table_outputs",
        ["document_id"],
    )
    op.create_index(
        "ix_normalized_table_outputs_workflow_run_id",
        "normalized_table_outputs",
        ["workflow_run_id"],
    )

    op.create_table(
        "document_schema_snapshots",
        sa.Column("id", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("workflow_run_id", sa.String(length=32), sa.ForeignKey("workflow_runs.id"), nullable=True),
        sa.Column("document_id", sa.String(length=32), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("schemas", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_document_schema_snapshots_document_id",
        "document_schema_snapshots",
        ["document_id"],
    )
    op.create_index(
        "ix_document_schema_snapshots_workflow_run_id",
        "document_schema_snapshots",
        ["workflow_run_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_document_schema_snapshots_workflow_run_id", table_name="document_schema_snapshots")
    op.drop_index("ix_document_schema_snapshots_document_id", table_name="document_schema_snapshots")
    op.drop_table("document_schema_snapshots")

    op.drop_index("ix_normalized_table_outputs_workflow_run_id", table_name="normalized_table_outputs")
    op.drop_index("ix_normalized_table_outputs_document_id", table_name="normalized_table_outputs")
    op.drop_table("normalized_table_outputs")
