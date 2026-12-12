"""书库专题书架与文史标引字段

Revision ID: d9e2b3c4f5a6
Revises: c8f1a2d3e4b5
Create Date: 2026-12-12 18:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd9e2b3c4f5a6'
down_revision: Union[str, Sequence[str], None] = 'c8f1a2d3e4b5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """为 books 补充文献性质、时代、地域列，并新建专题书架与多对多关联表。"""
    op.add_column('books', sa.Column('source_kind', sa.String(length=64), server_default='', nullable=False))
    op.add_column('books', sa.Column('era', sa.String(length=64), server_default='', nullable=False))
    op.add_column('books', sa.Column('region', sa.String(length=64), server_default='', nullable=False))
    op.create_index('ix_books_source_kind', 'books', ['source_kind'], unique=False)
    op.create_index('ix_books_era', 'books', ['era'], unique=False)

    op.create_table(
        'book_shelves',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('parent_id', sa.Integer(), nullable=True),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('description', sa.String(length=512), server_default='', nullable=False),
        sa.Column('sort_order', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_book_shelves_parent', 'book_shelves', ['parent_id'], unique=False)

    op.create_table(
        'books_shelves',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('shelf_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['book_id'], ['books.id']),
        sa.ForeignKeyConstraint(['shelf_id'], ['book_shelves.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('book_id', 'shelf_id', name='uq_books_shelves'),
    )
    op.create_index('ix_books_shelves_shelf', 'books_shelves', ['shelf_id'], unique=False)


def downgrade() -> None:
    """回滚专题书架表与文史列。"""
    op.drop_index('ix_books_shelves_shelf', table_name='books_shelves')
    op.drop_table('books_shelves')
    op.drop_index('ix_book_shelves_parent', table_name='book_shelves')
    op.drop_table('book_shelves')
    with op.batch_alter_table('books', schema=None) as batch_op:
        batch_op.drop_index('ix_books_era')
        batch_op.drop_index('ix_books_source_kind')
        batch_op.drop_column('region')
        batch_op.drop_column('era')
        batch_op.drop_column('source_kind')
