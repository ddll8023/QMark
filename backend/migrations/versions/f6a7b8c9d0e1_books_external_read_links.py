"""书库外部阅读链接与续读位置字段：版本新增在线阅读网址，书目新增上次阅读位置。"""

from alembic import op
from sqlalchemy import Column, String, inspect

revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """补 read_url 与 last_read_* 列；启动补表可能已含该列，存在时跳过。"""
    bind = op.get_bind()
    inspector = inspect(bind)
    edition_columns = {col["name"] for col in inspector.get_columns("book_editions")}
    if "read_url" not in edition_columns:
        op.add_column(
            "book_editions",
            Column("read_url", String(1024), nullable=False, server_default=""),
        )
    book_columns = {col["name"] for col in inspector.get_columns("books")}
    if "last_read_url" not in book_columns:
        op.add_column(
            "books",
            Column("last_read_url", String(1024), nullable=False, server_default=""),
        )
    if "last_read_label" not in book_columns:
        op.add_column(
            "books",
            Column("last_read_label", String(255), nullable=False, server_default=""),
        )


def downgrade() -> None:
    """移除新增列；回滚后外部阅读链接与续读位置记录丢失，仅用于结构回退。"""
    bind = op.get_bind()
    inspector = inspect(bind)
    edition_columns = {col["name"] for col in inspector.get_columns("book_editions")}
    if "read_url" in edition_columns:
        with op.batch_alter_table("book_editions", schema=None) as batch_op:
            batch_op.drop_column("read_url")
    book_columns = {col["name"] for col in inspector.get_columns("books")}
    for column_name in ("last_read_url", "last_read_label"):
        if column_name in book_columns:
            with op.batch_alter_table("books", schema=None) as batch_op:
                batch_op.drop_column(column_name)
