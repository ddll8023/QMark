"""书库实体：书籍与载体、独立作品与文本版本、人物署名、专题与标签，书籍目录的收录关系与章节作品软链接。"""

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
    """书目本体：仅书名必填，承载书目信息、阅读状态与评分。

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
    # 外部在线阅读（如识典古籍）续读位置：章节链接与可读位置标签，空表示尚未记录
    last_read_url: Mapped[str] = mapped_column(String(1024), nullable=False, default="", server_default="")
    last_read_label: Mapped[str] = mapped_column(String(255), nullable=False, default="", server_default="")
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
    # 第三方在线阅读网址（如识典古籍），与文件下载地址分列，不计入「含下载地址」筛选
    read_url: Mapped[str] = mapped_column(String(1024), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Author(Base):
    """作者规范实体：按稳定 ID 区分同名人物，支撑按作者聚合与分面筛选。"""

    __tablename__ = "authors"
    aliases: Mapped[str] = mapped_column(String(512), default="", server_default="")
    lifespan: Mapped[str] = mapped_column(String(128), default="", server_default="")
    bio: Mapped[str] = mapped_column(String(4000), default="", server_default="")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # MySQL 5.7 utf8mb4 下索引列上限 191 字符。
    name: Mapped[str] = mapped_column(String(191), nullable=False)
    sort_name: Mapped[str] = mapped_column(String(191), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class BookAuthor(Base):
    """书目署名：按人物 ID 和角色区分，保留顺序；角色定义见 schemas.AuthorRole。"""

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


class Work(Base):
    """独立篇目，不依赖书目存在。"""

    __tablename__ = "works"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class WorkText(Base):
    """正文版本，目录只引用其标识。"""

    __tablename__ = "work_texts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_id: Mapped[int] = mapped_column(Integer, ForeignKey("works.id"), nullable=False)
    label: Mapped[str] = mapped_column(String(191), nullable=False)
    source: Mapped[str] = mapped_column(String(512), nullable=False)
    content: Mapped[str] = mapped_column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False)


class WorkAuthor(Base):
    """按角色和顺序署名。"""

    __tablename__ = "work_authors"

    work_id: Mapped[int] = mapped_column(Integer, ForeignKey("works.id"), primary_key=True)
    author_id: Mapped[int] = mapped_column(Integer, ForeignKey("authors.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(32), primary_key=True)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)


class WorkTag(Base):
    """复用书库标签。"""

    __tablename__ = "work_tags"

    work_id: Mapped[int] = mapped_column(Integer, ForeignKey("works.id"), primary_key=True)
    tag_id: Mapped[int] = mapped_column(Integer, ForeignKey("book_tags.id"), primary_key=True)


class WorkShelf(Base):
    """复用专题书架。"""

    __tablename__ = "work_shelves"

    work_id: Mapped[int] = mapped_column(Integer, ForeignKey("works.id"), primary_key=True)
    shelf_id: Mapped[int] = mapped_column(Integer, ForeignKey("book_shelves.id"), primary_key=True)


class BookChapter(Base):
    """书籍目录项：普通章保存正文，收录项以 text_id 引用作品文本，标题与顺序归书内目录。

    普通章删除时写 deleted_at 进入本书章节回收站，正文与软链接保留供恢复；
    收录项不进回收站，删除即解除收录。
    """

    __tablename__ = "book_chapters"
    text_id: Mapped[int | None] = mapped_column(ForeignKey("work_texts.id"), index=True)
    __table_args__ = (
        Index("ix_book_chapters_book_order", "book_id", "sort_order"),
        Index("ix_book_chapters_book_deleted", "book_id", "deleted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(
        Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False, default=""
    )
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class BookChapterLink(Base):
    """章节作品软链接：挂在章节或章内小节上，只作单向跳转，不承载正文也不参与引用保护。

    work_id 不设外键：作品可被彻底删除后链接保留为失效态，外键会阻断删除或级联清除；
    删除章节时由服务层显式清理本表，不依赖数据库级联。
    """

    __tablename__ = "book_chapter_links"
    __table_args__ = (
        Index("ix_book_chapter_links_chapter", "chapter_id", "sort_order"),
        Index("ix_book_chapter_links_work", "work_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("book_chapters.id"), nullable=False)
    anchor: Mapped[str | None] = mapped_column(String(64), nullable=True, default=None)
    work_id: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="", server_default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
