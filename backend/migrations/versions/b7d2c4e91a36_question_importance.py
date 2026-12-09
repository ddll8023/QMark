"""题目重要性字段

Revision ID: b7d2c4e91a36
Revises: 4de4f989550a
Create Date: 2026-12-09 10:12:03.418762

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b7d2c4e91a36'
down_revision: Union[str, Sequence[str], None] = '4de4f989550a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """给已有题目补重要性列。

    server_default 让历史行直接取 0，无需额外回填；线上 MySQL 5.7 与本地 SQLite
    都支持这种带默认值的加列。
    """
    op.add_column(
        'questions',
        sa.Column('importance', sa.Integer(), server_default='0', nullable=False),
    )


def downgrade() -> None:
    """删列走 batch：旧版 SQLite 不支持直接 DROP COLUMN。"""
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.drop_column('importance')
