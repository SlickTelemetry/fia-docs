"""Add FIA schema-aware metadata columns to agent_outputs."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0007_agent_output_fia_metadata"
down_revision = "0006_schema_aware_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "agent_outputs",
        sa.Column("fia_document_type", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "agent_outputs",
        sa.Column("fia_schemas_used", sa.JSON(), nullable=True),
    )
    op.add_column(
        "agent_outputs",
        sa.Column("fia_classification_method", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "agent_outputs",
        sa.Column("fia_classification_confidence", sa.Float(), nullable=True),
    )
    op.add_column(
        "agent_outputs",
        sa.Column("fia_validation_result", sa.JSON(), nullable=True),
    )
    op.create_index(
        "ix_agent_outputs_fia_document_type",
        "agent_outputs",
        ["fia_document_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_agent_outputs_fia_document_type", table_name="agent_outputs")
    op.drop_column("agent_outputs", "fia_validation_result")
    op.drop_column("agent_outputs", "fia_classification_confidence")
    op.drop_column("agent_outputs", "fia_classification_method")
    op.drop_column("agent_outputs", "fia_schemas_used")
    op.drop_column("agent_outputs", "fia_document_type")
