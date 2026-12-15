"""章节回收站字段：普通章软删除后可恢复。"""

from alembic import op
from sqlalchemy import Column, DateTime, inspect

revision = "e5f6a7b8c9d0"
down_revision = "d4e5f6a7b8c9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """补 deleted_at 列与书目+删除时间索引；启动补表可能已含该列，存在时跳过。"""
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("book_chapters")}
    if "deleted_at" not in columns:
        op.add_column("book_chapters", Column("deleted_at", DateTime, nullable=True))
    indexes = {idx["name"] for idx in inspect(bind).get_indexes("book_chapters")}
    if "ix_book_chapters_book_deleted" not in indexes:
        op.create_index(
            "ix_book_chapters_book_deleted", "book_chapters", ["book_id", "deleted_at"]
        )


def downgrade() -> None:
    """移除索引与列；回滚后软删章节重新出现在目录，仅用于结构回退。"""
    bind = op.get_bind()
    inspector = inspect(bind)
    indexes = {idx["name"] for idx in inspector.get_indexes("book_chapters")}
    if "ix_book_chapters_book_deleted" in indexes:
        op.drop_index("ix_book_chapters_book_deleted", table_name="book_chapters")
    columns = {col["name"] for col in inspect(bind).get_columns("book_chapters")}
    if "deleted_at" in columns:
        with op.batch_alter_table("book_chapters", schema=None) as batch_op:
            batch_op.drop_column("deleted_at")
