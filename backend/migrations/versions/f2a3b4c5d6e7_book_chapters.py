"""书籍分章节正文存储

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-12 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'f2a3b4c5d6e7'
down_revision: Union[str, Sequence[str], None] = 'e1f2a3b4c5d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """移除 books.notes，新建 book_chapters 分章存储表。"""
    with op.batch_alter_table('books', schema=None) as batch_op:
        batch_op.drop_column('notes')

    op.create_table(
        'book_chapters',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('content', sa.Text().with_variant(mysql.MEDIUMTEXT(), 'mysql'), nullable=False),
        sa.Column('word_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('sort_order', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['book_id'], ['books.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_book_chapters_book_order', 'book_chapters', ['book_id', 'sort_order'], unique=False)


def downgrade() -> None:
    """回滚章节表并恢复 books.notes。"""
    op.drop_index('ix_book_chapters_book_order', table_name='book_chapters')
    op.drop_table('book_chapters')
    op.add_column(
        'books',
        sa.Column('notes', sa.Text().with_variant(mysql.MEDIUMTEXT(), 'mysql'), nullable=False),
    )
