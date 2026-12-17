"""书库模块的 HTTP 输入输出模型。"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

ReadingStatus = Literal["want_to_read", "reading", "read", "on_hold"]
EditionFormat = Literal["paper", "epub", "pdf", "audio", "other", ""]
AuthorRole = Literal["author", "editor", "collator", "annotator", "translator"]
BookSortBy = Literal["updated_at", "created_at", "title_sort", "author_sort", "rating"]
SortOrder = Literal["asc", "desc"]
BatchAction = Literal[
    "set_status",
    "add_shelves",
    "remove_shelves",
    "add_tags",
    "delete",
    "restore",
    "purge",
]


class BookAuthorIn(BaseModel):
    """书目作者入参：使用人物 ID，未指定时仅允许新姓名，role 区分著/编/校/注/译。"""

    id: int | None = Field(default=None, gt=0)
    name: str = Field(min_length=1, max_length=191)
    role: AuthorRole = "author"


class BookEditionIn(BaseModel):
    """载体版本入参：用于书目新建时内联填写主载体或独立维护版本。"""

    edition_statement: str = Field(default="", max_length=191)
    isbn13: str = Field(default="", max_length=32)
    isbn10: str = Field(default="", max_length=32)
    publisher: str = Field(default="", max_length=191)
    pub_date: str = Field(default="", max_length=32)
    page_count: int | None = Field(default=None, ge=1, le=50000)
    format: EditionFormat = ""
    download_url: str = Field(default="", max_length=1024)
    download_note: str = Field(default="", max_length=255)
    read_url: str = Field(default="", max_length=1024)


class BookCreateRequest(BaseModel):
    """新建书目：仅书名必填，可指定署名、标签、多专题及内联主版本。"""

    title: str = Field(min_length=1, max_length=255)
    subtitle: str = Field(default="", max_length=255)
    original_title: str = Field(default="", max_length=255)
    language: str = Field(default="", max_length=64)
    description: str = ""
    series: str = Field(default="", max_length=191)
    series_index: float | None = Field(default=None, ge=0)
    cover_url: str = Field(default="", max_length=1024)
    reading_status: ReadingStatus = "want_to_read"
    rating: int | None = Field(default=None, ge=1, le=5)
    started_at: date | None = None
    finished_at: date | None = None
    authors: list[BookAuthorIn] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    shelf_ids: list[int] = Field(default_factory=list)
    edition: BookEditionIn | None = None


class BookUpdateRequest(BaseModel):
    """更新书目：未传字段保持原值；authors/tags/shelf_ids 传 None 表示不动，空列表表示清空。"""

    id: int
    title: str | None = Field(default=None, min_length=1, max_length=255)
    subtitle: str | None = Field(default=None, max_length=255)
    original_title: str | None = Field(default=None, max_length=255)
    language: str | None = Field(default=None, max_length=64)
    description: str | None = None
    series: str | None = Field(default=None, max_length=191)
    series_index: float | None = Field(default=None, ge=0)
    clear_series_index: bool = False
    cover_url: str | None = Field(default=None, max_length=1024)
    reading_status: ReadingStatus | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    clear_rating: bool = False
    started_at: date | None = None
    clear_started_at: bool = False
    finished_at: date | None = None
    clear_finished_at: bool = False
    last_read_url: str | None = Field(default=None, max_length=1024)
    last_read_label: str | None = Field(default=None, max_length=255)
    authors: list[BookAuthorIn] | None = None
    tags: list[str] | None = None
    shelf_ids: list[int] | None = None


class BookIdRequest(BaseModel):
    """按书目主键操作。"""

    id: int


class BookStatusUpdateRequest(BaseModel):
    """快速调整阅读状态或评分。"""

    id: int
    reading_status: ReadingStatus | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    clear_rating: bool = False


class BookBatchRequest(BaseModel):
    """批量操作书目：状态变更、专题归属、标签追加或删除恢复。"""

    book_ids: list[int] = Field(min_length=1, max_length=500)
    action: BatchAction
    reading_status: ReadingStatus | None = None
    shelf_ids: list[int] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class BookShelfCreateRequest(BaseModel):
    """新建专题书架。"""

    name: str = Field(min_length=1, max_length=128)
    parent_id: int | None = None
    description: str = Field(default="", max_length=512)
    sort_order: int = 0


class BookShelfUpdateRequest(BaseModel):
    """更新专题书架。"""

    id: int
    name: str | None = Field(default=None, min_length=1, max_length=128)
    parent_id: int | None = None
    clear_parent: bool = False
    description: str | None = Field(default=None, max_length=512)
    sort_order: int | None = None


class BookShelfIdRequest(BaseModel):
    """按专题书架主键操作。"""

    id: int


class BookEditionCreateRequest(BookEditionIn):
    """为既有书目新增一条载体版本记录。"""

    book_id: int


class BookEditionUpdateRequest(BaseModel):
    """更新既有版本记录。"""

    id: int
    edition_statement: str | None = Field(default=None, max_length=191)
    isbn13: str | None = Field(default=None, max_length=32)
    isbn10: str | None = Field(default=None, max_length=32)
    publisher: str | None = Field(default=None, max_length=191)
    pub_date: str | None = Field(default=None, max_length=32)
    page_count: int | None = Field(default=None, ge=1, le=50000)
    clear_page_count: bool = False
    format: EditionFormat | None = None
    download_url: str | None = Field(default=None, max_length=1024)
    download_note: str | None = Field(default=None, max_length=255)
    read_url: str | None = Field(default=None, max_length=1024)


class BookEditionIdRequest(BaseModel):
    """按版本主键删除版本记录。"""

    id: int


class BookFilterRequest(BaseModel):
    """书目分页筛选：专题、未归入专题、下载、署名、标签、阅读状态及回收站范围。"""

    shelf_id: int | None = None
    unfiled_only: bool = False
    has_download: bool = False
    reading_status: ReadingStatus | None = None
    tag_id: int | None = None
    author_id: int | None = None
    format: EditionFormat | None = None
    min_rating: int | None = Field(default=None, ge=1, le=5)
    keyword: str = ""
    deleted: bool = False
    sort_by: BookSortBy = "updated_at"
    order: SortOrder = "desc"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class BookImportItem(BaseModel):
    """JSON 批量导入单条书目结构，仅 title 必填。"""

    title: str = Field(min_length=1, max_length=255)
    subtitle: str = ""
    original_title: str = ""
    language: str = ""
    description: str = ""
    series: str = ""
    series_index: float | None = Field(default=None, ge=0)
    cover_url: str = ""
    reading_status: ReadingStatus = "want_to_read"
    rating: int | None = Field(default=None, ge=1, le=5)
    started_at: date | None = None
    finished_at: date | None = None
    authors: list[BookAuthorIn | str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    shelf_ids: list[int] = Field(default_factory=list)
    editions: list[BookEditionIn] = Field(default_factory=list)


class BookImportRequest(BaseModel):
    """结构化 JSON 批量导入请求。"""

    items: list[BookImportItem] = Field(min_length=1, max_length=500)
    skip_existing: bool = True


class BookAuthorOut(BaseModel):
    """作者输出。"""

    id: int
    name: str
    role: AuthorRole
    sequence: int


class BookTagOut(BaseModel):
    """标签输出。"""

    id: int
    name: str


class BookShelfOut(BaseModel):
    """专题书架输出。"""

    id: int
    parent_id: int | None
    name: str
    description: str
    sort_order: int
    book_count: int = 0
    work_count: int = 0


class BookEditionOut(BaseModel):
    """版本载体输出。"""

    id: int
    book_id: int
    edition_statement: str
    isbn13: str
    isbn10: str
    publisher: str
    pub_date: str
    page_count: int | None
    format: str
    download_url: str
    download_note: str
    read_url: str
    created_at: datetime
    updated_at: datetime


class BookChapterSummaryOut(BaseModel):
    """章节目录项（不含正文，供目录、回收站与概览展示）。"""

    id: int
    book_id: int
    text_id: int | None = None
    title: str
    word_count: int
    sort_order: int
    updated_at: datetime
    deleted_at: datetime | None = None


class BookChapterHeadingOut(BaseModel):
    """章节正文内的小节标题与稳定锚点。"""

    anchor: str
    level: int
    title: str


class BookChapterDetailOut(BookChapterSummaryOut):
    """单章完整详情（含正文内容与小节锚点）。"""

    content: str
    created_at: datetime
    headings: list[BookChapterHeadingOut] = Field(default_factory=list)


class BookChapterLinkOut(BaseModel):
    """章节作品软链接：anchor 为空即章级；valid 为作品与小节当前均可用。"""

    id: int
    chapter_id: int
    anchor: str | None = None
    title: str
    work_id: int
    work_title: str | None = None
    valid: bool
    work_deleted: bool = False
    section_missing: bool = False


class BookChapterLinkCreateRequest(BaseModel):
    """在章节或指定小节处单向链接一部未删除的作品。"""

    chapter_id: int = Field(gt=0)
    work_id: int = Field(gt=0)
    anchor: str | None = Field(default=None, max_length=64)


class BookChapterLinkIdRequest(BaseModel):
    """按链接主键操作。"""

    id: int = Field(gt=0)


class BookChapterCreateRequest(BaseModel):
    """新建目录项：未指定 text_id 时保存普通正文，指定后仅引用该作品文本。"""

    book_id: int
    title: str = Field(min_length=1, max_length=255)
    text_id: int | None = Field(default=None, gt=0)
    content: str = ""
    sort_order: int | None = None


class BookChapterUpdateRequest(BaseModel):
    """更新目录标题或顺序；引用项不得提交 content，包括空字符串。"""

    id: int
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = None
    sort_order: int | None = None


class BookChapterIdRequest(BaseModel):
    """按章节主键操作。"""

    id: int


class BookChapterBatchRequest(BaseModel):
    """按书目批量操作目录项（删除、恢复或彻底删除回收站章节）。"""

    book_id: int
    ids: list[int] = Field(min_length=1, max_length=5000)


class BookChapterBatchResultOut(BaseModel):
    """批量删除结果：软删除进回收站的普通章数与直接解除收录的引用项数。"""

    deleted: int
    unlinked: int


class BookChapterReorderRequest(BaseModel):
    """批量重排指定书籍下的章节顺序。"""

    book_id: int
    chapter_ids: list[int] = Field(min_length=1)


class BookChapterImportItem(BaseModel):
    """拆章导入单章结构。"""

    title: str = Field(min_length=1, max_length=255)
    content: str = ""


class BookChapterImportRequest(BaseModel):
    """将拆章文本作为普通章追加或替换整份目录；替换不删除引用的作品。"""

    book_id: int
    chapters: list[BookChapterImportItem] = Field(min_length=1, max_length=2000)
    replace_existing: bool = False


class BookSummaryOut(BaseModel):
    """列表项摘要：含章节统计与下载状态，不含正文内容。"""

    id: int
    title: str
    subtitle: str
    cover_url: str
    reading_status: ReadingStatus
    rating: int | None
    series: str
    series_index: float | None
    authors: list[BookAuthorOut]
    tags: list[BookTagOut]
    shelves: list[BookShelfOut]
    edition_count: int
    has_download: bool
    chapter_count: int
    total_words: int
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class BookDetailOut(BookSummaryOut):
    """书目详情：含简介、章节目录摘要与完整版本列表。"""

    original_title: str
    language: str
    description: str
    started_at: date | None
    finished_at: date | None
    last_read_url: str
    last_read_label: str
    chapters: list[BookChapterSummaryOut]
    editions: list[BookEditionOut]


class BookPageOut(BaseModel):
    """分页响应。"""

    items: list[BookSummaryOut]
    total: int
    page: int
    page_size: int


class FacetItemOut(BaseModel):
    """通用分面候选项及命中数。"""

    id: int
    name: str
    book_count: int


class NamedCountOut(BaseModel):
    """字符串维度（文献性质/时代/状态）计数。"""

    value: str
    book_count: int


class BookFacetsOut(BaseModel):
    """馆藏概览与分面筛选候选集合。"""

    shelves: list[BookShelfOut]
    authors: list[FacetItemOut]
    tags: list[FacetItemOut]
    statuses: list[NamedCountOut]
    total_books: int
    reading_count: int
    unfiled_count: int
    download_count: int
    deleted_count: int


class BookImportResultOut(BaseModel):
    """批量导入结果。"""

    imported: list[dict[str, object]]
    skipped: list[dict[str, str]]
    failed: list[dict[str, str]]
