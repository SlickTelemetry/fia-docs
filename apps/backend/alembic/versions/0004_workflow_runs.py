"""Add workflow_runs table for LangGraph checkpoints."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0004_workflow_runs"
down_revision = "0003_add_document_summaries"
branch_labels = None
depends_on = None


def upgrade() -> None:
    workflow_status_enum = postgresql.ENUM(
        "pending",
        "running",
        "awaiting_review",
        "completed",
        "failed",
        name="workflowstatus",
        create_type=False,
    )
    workflow_status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "workflow_runs",
        sa.Column("id", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("document_id", sa.String(length=32), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("langgraph_run_id", sa.String(length=64), nullable=False),
        sa.Column("status", workflow_status_enum, nullable=False, server_default="pending"),
        sa.Column("current_node", sa.String(length=64), nullable=True),
        sa.Column("state", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("checkpoint", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("resumed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_workflow_runs_document_id", "workflow_runs", ["document_id"])
    op.create_index("ix_workflow_runs_langgraph_run_id", "workflow_runs", ["langgraph_run_id"])


def downgrade() -> None:
    op.drop_index("ix_workflow_runs_langgraph_run_id", table_name="workflow_runs")
    op.drop_index("ix_workflow_runs_document_id", table_name="workflow_runs")
    op.drop_table("workflow_runs")
    postgresql.ENUM(
        "pending",
        "running",
        "awaiting_review",
        "completed",
        "failed",
        name="workflowstatus",
        create_type=False,
    ).drop(op.get_bind(), checkfirst=True)
