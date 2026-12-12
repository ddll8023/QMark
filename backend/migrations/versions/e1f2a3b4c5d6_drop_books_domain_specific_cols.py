"""移除领域绑定的文史专属列

Revision ID: e1f2a3b4c5d6
Revises: d9e2b3c4f5a6
Create Date: 2026-12-12 18:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e1f2a3b4c5d6'
down_revision: Union[str, Sequence[str], None] = 'd9e2b3c4f5a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """移除 books 的 source_kind、era、region 列及索引，保持书库全学科通用。"""
    with op.batch_alter_table('books', schema=None) as batch_op:
        batch_op.drop_index('ix_books_era')
        batch_op.drop_index('ix_books_source_kind')
        batch_op.drop_column('region')
        batch_op.drop_column('era')
        batch_op.drop_column('source_kind')


def downgrade() -> None:
    """恢复三列。"""
    op.add_column('books', sa.Column('source_kind', sa.String(length=64), server_default='', nullable=False))
    op.add_column('books', sa.Column('era', sa.String(length=64), server_default='', nullable=False))
    op.add_column('books', sa.Column('region', sa.String(length=64), server_default='', nullable=False))
    op.create_index('ix_books_source_kind', 'books', ['source_kind'], unique=False)
    op.create_index('ix_books_era', 'books', ['era'], unique=False)
