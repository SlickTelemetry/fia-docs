"""add document summary metadata

Revision ID: 0003_add_document_summaries
Revises: 0002_add_document_scope
Create Date: 2025-10-30 00:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_add_document_summaries"
down_revision: Union[str, None] = "0002_add_document_scope"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column(
        "documents",
        sa.Column("summary_generated_at", sa.DateTime(timezone=False), nullable=True),
    )
    op.add_column("documents", sa.Column("summary_highlights", sa.JSON(), nullable=True))
    op.add_column("documents", sa.Column("word_count", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("character_count", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "character_count")
    op.drop_column("documents", "word_count")
    op.drop_column("documents", "summary_highlights")
    op.drop_column("documents", "summary_generated_at")
    op.drop_column("documents", "summary")
