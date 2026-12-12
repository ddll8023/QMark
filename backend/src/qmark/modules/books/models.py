"""书库实体：书目本体、按需版本载体，以及作者与标签多值关联。"""

from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from qmark.db.base import Base


class Book(Base):
    """书目本体：仅书名必填，承载个人阅读状态、评分与纯文本/Markdown 笔记。

    文件下载地址与具体出版信息不存于本表，统一归口 book_editions，保持单一数据源。
    deleted_at 非空即视为进入书库回收站，恢复时清空。
    """

    __tablename__ = "books"
    __table_args__ = (
        Index("ix_books_deleted_status", "deleted_at", "reading_status"),
        Index("ix_books_title_sort", "title_sort"),
        Index("ix_books_author_sort", "author_sort"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(255), nullable=False, default="", server_default="")
    original_title: Mapped[str] = mapped_column(String(255), nullable=False, default="", server_default="")
    language: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
    description: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False, default=""
    )
    series: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    series_index: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    cover_url: Mapped[str] = mapped_column(String(1024), nullable=False, default="", server_default="")
    # 排序键由服务端在写入时统一派生，用于跨中英文稳定排序。
    title_sort: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    author_sort: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    # 阅读状态：want_to_read / reading / read / on_hold
    reading_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="want_to_read", server_default="want_to_read"
    )
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    started_at: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    finished_at: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class BookEdition(Base):
    """书目载体与版本：按需创建，承载 ISBN、出版信息、格式与文件下载地址。"""

    __tablename__ = "book_editions"
    __table_args__ = (
        Index("ix_book_editions_book", "book_id"),
        Index("ix_book_editions_isbn13", "isbn13"),
        Index("ix_book_editions_format", "format"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    edition_statement: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    isbn13: Mapped[str] = mapped_column(String(32), nullable=False, default="", server_default="")
    isbn10: Mapped[str] = mapped_column(String(32), nullable=False, default="", server_default="")
    publisher: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    pub_date: Mapped[str] = mapped_column(String(32), nullable=False, default="", server_default="")
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    # 载体格式：paper / epub / pdf / audio / other
    format: Mapped[str] = mapped_column(String(32), nullable=False, default="", server_default="")
    download_url: Mapped[str] = mapped_column(String(1024), nullable=False, default="", server_default="")
    download_note: Mapped[str] = mapped_column(String(255), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Author(Base):
    """作者规范实体：同一作者名归一管理，支撑按作者聚合与分面筛选。"""

    __tablename__ = "authors"
    __table_args__ = (UniqueConstraint("name", name="uq_authors_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # MySQL 5.7 utf8mb4 下索引列上限 191 字符。
    name: Mapped[str] = mapped_column(String(191), nullable=False)
    sort_name: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class BookAuthor(Base):
    """书目与作者的多对多关联，保留署名顺序与角色（author / translator / editor）。"""

    __tablename__ = "book_authors"
    __table_args__ = (
        UniqueConstraint("book_id", "author_id", "role", name="uq_book_author_role"),
        Index("ix_book_authors_author", "author_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="author", server_default="author")
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class BookTag(Base):
    """书目标签：用于主题多值标引与分面过滤。"""

    __tablename__ = "book_tags"
    __table_args__ = (UniqueConstraint("name", name="uq_book_tags_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class BookTagLink(Base):
    """书目与标签的多对多关联。"""

    __tablename__ = "books_tags"
    __table_args__ = (
        UniqueConstraint("book_id", "tag_id", name="uq_books_tags"),
        Index("ix_books_tags_tag", "tag_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    tag_id: Mapped[int] = mapped_column(ForeignKey("book_tags.id"), nullable=False)


class BookShelf(Base):
    """专题书架：支持层级结构（parent_id），按研究专题或学科组织馆藏。"""

    __tablename__ = "book_shelves"
    __table_args__ = (Index("ix_book_shelves_parent", "parent_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    parent_id: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(String(512), nullable=False, default="", server_default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class BookShelfLink(Base):
    """书目与专题书架的多对多关联（一本书可同时归入多个研究专题）。"""

    __tablename__ = "books_shelves"
    __table_args__ = (
        UniqueConstraint("book_id", "shelf_id", name="uq_books_shelves"),
        Index("ix_books_shelves_shelf", "shelf_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    shelf_id: Mapped[int] = mapped_column(ForeignKey("book_shelves.id"), nullable=False)


class BookChapter(Base):
    """书籍正文章节：分章存储长篇文本，阅读器按章按需加载渲染。"""

    __tablename__ = "book_chapters"
    __table_args__ = (Index("ix_book_chapters_book_order", "book_id", "sort_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False, default=""
    )
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )
