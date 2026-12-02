"""文档实体：保存 Markdown 原文与章节大纲快照。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from qmark.db.base import Base


class Document(Base):
    """Markdown 文档，category_id 始终指向有效分类；deleted_at 非空表示位于回收站。

    列在数据库层保留 nullable，业务写入由服务层归一到暂存箱；
    启动时 backfill_inbox 为历史空值补上归属。excerpt 与 word_count 由保存时从正文派生，
    仅供列表展示，不参与定位逻辑。

    parent_id 指向同分类的父文档，构成目录树；为空表示根层。sort_order 决定同级顺序。
    数据库不声明 parent_id 的自引用外键，层级合法性由服务层校验。

    is_group 标记目录里的分组节点：它与文档同表同层，只在导航里承担「再分一层」的作用，
    content 恒为空、不派生摘要与字数、不进入编辑器。分组由文档行承载而非独立表，
    使父级校验、上提与排序逻辑在分组与文档之间完全一致。
    """

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
    parent_id: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_group: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    # MySQL 的 TEXT 上限 65535 字节，单篇笔记正文实测已过 8 万字节，改 MEDIUMTEXT。
    content: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False
    )
    headings_json: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False, default="[]"
    )
    excerpt: Mapped[str] = mapped_column(String(240), nullable=False, default="", server_default="")
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

