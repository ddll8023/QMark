"""章节作品软链接表：章节或章内小节单向指向独立作品，不承载正文。"""

from alembic import op
from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, inspect, text

revision = "d4e5f6a7b8c9"
down_revision = "a3b4c5d6e7f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """建表；启动补表可能已建出同结构表，存在时跳过。"""
    inspector = inspect(op.get_bind())
    if inspector.has_table("book_chapter_links"):
        return
    op.create_table(
        "book_chapter_links",
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("chapter_id", Integer, ForeignKey("book_chapters.id"), nullable=False),
        Column("anchor", String(64), nullable=True),
        Column("work_id", Integer, nullable=False),
        Column("title", String(255), nullable=False, server_default=""),
        Column("sort_order", Integer, nullable=False, server_default="0"),
        Column("created_at", DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_book_chapter_links_chapter", "book_chapter_links", ["chapter_id", "sort_order"])
    op.create_index("ix_book_chapter_links_work", "book_chapter_links", ["work_id"])


def downgrade() -> None:
    """回滚只移除软链接表，不影响章节正文与收录关系。"""
    inspector = inspect(op.get_bind())
    if not inspector.has_table("book_chapter_links"):
        return
    for name in ("ix_book_chapter_links_work", "ix_book_chapter_links_chapter"):
        if any(index["name"] == name for index in inspector.get_indexes("book_chapter_links")):
            op.drop_index(name, table_name="book_chapter_links")
    op.drop_table("book_chapter_links")
