"""题目与文档关联实体：支持整篇文档与具体章节两种粒度。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from qmark.db.base import Base


class QuestionDocumentLink(Base):
    """关联记录；document 粒度时 section_anchor 用空串占位以保留唯一约束。"""

    __tablename__ = "question_document_links"
    __table_args__ = (
        UniqueConstraint(
            "question_id",
            "document_id",
            "link_scope",
            "section_anchor",
            name="uq_question_document_target",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), nullable=False)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), nullable=False)
    link_scope: Mapped[str] = mapped_column(String(16), nullable=False)
    section_anchor: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    section_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
