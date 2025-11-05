"""add document id to schema proposals

Revision ID: 0002_add_document_scope
Revises: 0001_initial
Create Date: 2025-10-29 21:40:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0002_add_document_scope"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "schema_proposals",
        sa.Column("document_id", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_schema_proposals_document_id",
        "schema_proposals",
        ["document_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_schema_proposals_document_id",
        "schema_proposals",
        "documents",
        ["document_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_schema_proposals_document_id",
        "schema_proposals",
        type_="foreignkey",
    )
    op.drop_index("ix_schema_proposals_document_id", table_name="schema_proposals")
    op.drop_column("schema_proposals", "document_id")
