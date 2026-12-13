"""书库独立篇目与作者资料，旧目录的空引用表示普通章节。"""

from alembic import op
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, inspect, text
from sqlalchemy.dialects.mysql import MEDIUMTEXT

revision = "a3b4c5d6e7f8"
down_revision = "f2a3b4c5d6e7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """容忍启动补表已建的空白作品表：先按实际结构判断，再补齐缺失部分。"""
    inspector = inspect(op.get_bind())
    author_columns = {c["name"] for c in inspector.get_columns("authors")}
    if "aliases" not in author_columns:
        # SQLite 的唯一约束没有名字，批处理需要命名约定才能按名称删除。
        with op.batch_alter_table(
            "authors",
            naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
        ) as batch:
            batch.drop_constraint("uq_authors_name", type_="unique")
            batch.add_column(Column("aliases", String(512), nullable=False, server_default=""))
            batch.add_column(Column("lifespan", String(128), nullable=False, server_default=""))
            batch.add_column(Column("bio", String(4000), nullable=False, server_default=""))
    if not inspector.has_table("works"):
        op.create_table(
            "works",
            Column("id", Integer, primary_key=True),
            Column("title", String(255), nullable=False),
            Column("kind", String(64), nullable=False),
            Column("deleted_at", DateTime, nullable=True),
        )
    if not inspector.has_table("work_texts"):
        op.create_table(
            "work_texts",
            Column("id", Integer, primary_key=True),
            Column("work_id", Integer, ForeignKey("works.id"), nullable=False),
            Column("label", String(191), nullable=False),
            Column("source", String(512), nullable=False),
            Column("content", Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False),
            Column("word_count", Integer, nullable=False),
        )
    if not inspector.has_table("work_authors"):
        op.create_table(
            "work_authors",
            Column("work_id", Integer, ForeignKey("works.id"), primary_key=True),
            Column("author_id", Integer, ForeignKey("authors.id"), primary_key=True),
            Column("role", String(32), primary_key=True),
            Column("sequence", Integer, nullable=False),
        )
    if not inspector.has_table("work_tags"):
        op.create_table(
            "work_tags",
            Column("work_id", Integer, ForeignKey("works.id"), primary_key=True),
            Column("tag_id", Integer, ForeignKey("book_tags.id"), primary_key=True),
        )
    if not inspector.has_table("work_shelves"):
        op.create_table(
            "work_shelves",
            Column("work_id", Integer, ForeignKey("works.id"), primary_key=True),
            Column("shelf_id", Integer, ForeignKey("book_shelves.id"), primary_key=True),
        )
    chapter_columns = {c["name"] for c in inspector.get_columns("book_chapters")}
    if "text_id" not in chapter_columns:
        with op.batch_alter_table("book_chapters") as batch:
            batch.add_column(Column("text_id", Integer, nullable=True))
            batch.create_foreign_key("fk_chapter_text", "work_texts", ["text_id"], ["id"])
            batch.create_index("ix_book_chapters_text_id", ["text_id"])


def downgrade() -> None:
    db = op.get_bind()
    if db.scalar(text("SELECT COUNT(*) FROM works")) or db.scalar(text(
        "SELECT COUNT(*) FROM authors WHERE aliases <> '' OR lifespan <> '' OR bio <> ''"
    )) or db.execute(text("SELECT name FROM authors GROUP BY name HAVING COUNT(*) > 1")).first():
        raise RuntimeError("已有作品、作者资料或同名人物，不能无损回退")
    with op.batch_alter_table("book_chapters") as batch:
        batch.drop_index("ix_book_chapters_text_id")
        batch.drop_constraint("fk_chapter_text", type_="foreignkey")
        batch.drop_column("text_id")
    op.drop_table("work_shelves")
    op.drop_table("work_tags")
    op.drop_table("work_authors")
    op.drop_table("work_texts")
    op.drop_table("works")
    with op.batch_alter_table("authors") as batch:
        for column in ("aliases", "lifespan", "bio"):
            batch.drop_column(column)
        batch.create_unique_constraint("uq_authors_name", ["name"])
