"""题库实体：题目本体，以及「题目 → 文档/小标题」的多值关联。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from qmark.db.base import Base


class Question(Base):
    """题目本体：三种题型共用一张表，单选额外携带选项数组。

    category_id 是题目自带的归属维度，与所关联文档的分类相互独立——
    题目可以被多篇文档引用，归属必须自己能成立。options_json 只在
    single_choice 下有值，其余题型由服务层强制清空，避免脏数据。
    importance 是用户对题目的重要性评判；出题按 `max(1, 1 + importance)` 加权抽取，
    本字段只记录增量，不夹取范围。
    """

    __tablename__ = "questions"
    __table_args__ = (Index("ix_questions_category", "category_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(24), nullable=False)
    stem: Mapped[str] = mapped_column(Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False)
    # MySQL 不允许 TEXT 列带字面量默认值，默认值只在 Python 侧给。
    options_json: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False, default="[]"
    )
    answer: Mapped[str] = mapped_column(Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False)
    analysis: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False, default=""
    )
    # 重要性评判：默认 0 且不设上下限；出题按 max(1, 1 + importance) 加权，这里只记录用户的 ±1 调整。
    importance: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # 归档时间：关联文档全部进入回收站时写入，文档恢复后清空；非空即「归档待删除」。
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class QuestionLink(Base):
    """题目与文档的关联，落到文档大纲里的小标题。

    section_anchor 为空串表示只关联整篇文档；非空时必须命中该文档
    headings_json 中的锚点，section_title 存快照，供锚点失效时展示。
    唯一键按 (题目, 文档, 锚点) 去重，避免同一小节重复挂同一题。
    """

    __tablename__ = "question_links"
    __table_args__ = (
        UniqueConstraint("question_id", "document_id", "section_anchor", name="uq_question_link"),
        Index("ix_question_links_document", "document_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), nullable=False)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), nullable=False)
    section_anchor: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
    section_title: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
