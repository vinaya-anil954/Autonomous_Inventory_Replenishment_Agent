"""merge_branches

Revision ID: b844f7f93ac6
Revises: 4bf16370c71f, 8e1c586ff642
Create Date: 2026-06-28 22:01:07.802201

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b844f7f93ac6'
down_revision: Union[str, None] = ('4bf16370c71f', '8e1c586ff642')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass