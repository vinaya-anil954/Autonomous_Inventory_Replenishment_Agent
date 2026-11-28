"""add_policy_chunks_vector_table

Revision ID: f226cf9e3697
Revises: 667657a9a48a
Create Date: 2026-06-25 11:55:27.722741

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'f226cf9e3697'
down_revision: Union[str, None] = '667657a9a48a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        'policy_document_chunks',
        sa.Column('chunk_id', sa.UUID(), nullable=False),
        sa.Column('policy_id', sa.UUID(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('text_content', sa.String(), nullable=False),
        sa.Column('embedding', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ['policy_id'],
            ['policy_document.policy_id'],
            ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('chunk_id')
    )
    op.create_index(
        op.f('ix_policy_document_chunks_chunk_id'),
        'policy_document_chunks',
        ['chunk_id'],
        unique=False
    )

    op.execute(
        "ALTER TABLE policy_document_chunks "
        "ALTER COLUMN embedding TYPE vector(768) "
        "USING NULL"
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_policy_document_chunks_chunk_id'),
        table_name='policy_document_chunks'
    )
    op.drop_table('policy_document_chunks')