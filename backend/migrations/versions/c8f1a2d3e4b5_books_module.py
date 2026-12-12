"""书库模块建表迁移

Revision ID: c8f1a2d3e4b5
Revises: b7d2c4e91a36
Create Date: 2026-12-12 16:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'c8f1a2d3e4b5'
down_revision: Union[str, Sequence[str], None] = 'b7d2c4e91a36'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """创建书库模块 6 张表，兼容 MySQL 5.7 与 SQLite。"""
    op.create_table(
        'books',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('subtitle', sa.String(length=255), server_default='', nullable=False),
        sa.Column('original_title', sa.String(length=255), server_default='', nullable=False),
        sa.Column('language', sa.String(length=64), server_default='', nullable=False),
        sa.Column('description', sa.Text().with_variant(mysql.MEDIUMTEXT(), 'mysql'), nullable=False),
        sa.Column('series', sa.String(length=191), server_default='', nullable=False),
        sa.Column('series_index', sa.Float(), nullable=True),
        sa.Column('cover_url', sa.String(length=1024), server_default='', nullable=False),
        sa.Column('title_sort', sa.String(length=191), server_default='', nullable=False),
        sa.Column('author_sort', sa.String(length=191), server_default='', nullable=False),
        sa.Column('reading_status', sa.String(length=32), server_default='want_to_read', nullable=False),
        sa.Column('rating', sa.Integer(), nullable=True),
        sa.Column('started_at', sa.Date(), nullable=True),
        sa.Column('finished_at', sa.Date(), nullable=True),
        sa.Column('notes', sa.Text().with_variant(mysql.MEDIUMTEXT(), 'mysql'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_books_author_sort', 'books', ['author_sort'], unique=False)
    op.create_index('ix_books_deleted_status', 'books', ['deleted_at', 'reading_status'], unique=False)
    op.create_index('ix_books_title_sort', 'books', ['title_sort'], unique=False)

    op.create_table(
        'authors',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=191), nullable=False),
        sa.Column('sort_name', sa.String(length=191), server_default='', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_authors_name'),
    )

    op.create_table(
        'book_tags',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_book_tags_name'),
    )

    op.create_table(
        'book_editions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('edition_statement', sa.String(length=191), server_default='', nullable=False),
        sa.Column('isbn13', sa.String(length=32), server_default='', nullable=False),
        sa.Column('isbn10', sa.String(length=32), server_default='', nullable=False),
        sa.Column('publisher', sa.String(length=191), server_default='', nullable=False),
        sa.Column('pub_date', sa.String(length=32), server_default='', nullable=False),
        sa.Column('page_count', sa.Integer(), nullable=True),
        sa.Column('format', sa.String(length=32), server_default='', nullable=False),
        sa.Column('download_url', sa.String(length=1024), server_default='', nullable=False),
        sa.Column('download_note', sa.String(length=255), server_default='', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['book_id'], ['books.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_book_editions_book', 'book_editions', ['book_id'], unique=False)
    op.create_index('ix_book_editions_format', 'book_editions', ['format'], unique=False)
    op.create_index('ix_book_editions_isbn13', 'book_editions', ['isbn13'], unique=False)

    op.create_table(
        'book_authors',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('author_id', sa.Integer(), nullable=False),
        sa.Column('role', sa.String(length=32), server_default='author', nullable=False),
        sa.Column('sequence', sa.Integer(), server_default='0', nullable=False),
        sa.ForeignKeyConstraint(['author_id'], ['authors.id']),
        sa.ForeignKeyConstraint(['book_id'], ['books.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('book_id', 'author_id', 'role', name='uq_book_author_role'),
    )
    op.create_index('ix_book_authors_author', 'book_authors', ['author_id'], unique=False)

    op.create_table(
        'books_tags',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('tag_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['book_id'], ['books.id']),
        sa.ForeignKeyConstraint(['tag_id'], ['book_tags.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('book_id', 'tag_id', name='uq_books_tags'),
    )
    op.create_index('ix_books_tags_tag', 'books_tags', ['tag_id'], unique=False)


def downgrade() -> None:
    """回滚删除书库模块表。"""
    op.drop_index('ix_books_tags_tag', table_name='books_tags')
    op.drop_table('books_tags')
    op.drop_index('ix_book_authors_author', table_name='book_authors')
    op.drop_table('book_authors')
    op.drop_index('ix_book_editions_isbn13', table_name='book_editions')
    op.drop_index('ix_book_editions_format', table_name='book_editions')
    op.drop_index('ix_book_editions_book', table_name='book_editions')
    op.drop_table('book_editions')
    op.drop_table('book_tags')
    op.drop_table('authors')
    op.drop_index('ix_books_title_sort', table_name='books')
    op.drop_index('ix_books_deleted_status', table_name='books')
    op.drop_index('ix_books_author_sort', table_name='books')
    op.drop_table('books')
