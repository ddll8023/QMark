"""书目服务：管理书目与载体、专题及分面、普通章节与作品收录、章节作品软链接、导入和回收。"""

import re
from collections import defaultdict
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.books.models import (
    Author,
    Book,
    BookAuthor,
    BookChapter,
    BookChapterLink,
    BookEdition,
    BookShelf,
    BookShelfLink,
    BookTag,
    BookTagLink,
    Work,
    WorkShelf,
    WorkText,
)
from qmark.modules.books.author_service import author_sort, resolve_authors
from qmark.modules.books.schemas import (
    AuthorRole,
    BookAuthorIn,
    BookAuthorOut,
    BookBatchRequest,
    BookChapterBatchRequest,
    BookChapterBatchResultOut,
    BookChapterCreateRequest,
    BookChapterDetailOut,
    BookChapterHeadingOut,
    BookChapterImportRequest,
    BookChapterLinkCreateRequest,
    BookChapterLinkOut,
    BookChapterReorderRequest,
    BookChapterSummaryOut,
    BookChapterUpdateRequest,
    BookCreateRequest,
    BookDetailOut,
    BookEditionCreateRequest,
    BookEditionIn,
    BookEditionOut,
    BookEditionUpdateRequest,
    BookFacetsOut,
    BookFilterRequest,
    BookImportRequest,
    BookImportResultOut,
    BookShelfCreateRequest,
    BookShelfOut,
    BookShelfUpdateRequest,
    BookStatusUpdateRequest,
    BookSummaryOut,
    BookTagOut,
    BookUpdateRequest,
    FacetItemOut,
    NamedCountOut,
    ReadingStatus,
)
from qmark.modules.documents import outline
from qmark.modules.documents.derive import count_words

_LEADING_ARTICLE_RE = re.compile(r"^(?:the|an|a)\s+", re.IGNORECASE)
_BOOK_PUNCT_RE = re.compile(r"^[《〈「『\"'\s]+|[》〉」』\"'\s]+$")
_DANGEROUS_URL_RE = re.compile(r"^\s*(?:javascript|vbscript|data)\s*:", re.IGNORECASE)
_VALID_ROLES: set[str] = {"author", "editor", "collator", "annotator", "translator"}


def _utcnow() -> datetime:
    """与库内默认值一致：写入无时区的 UTC 时间。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _validate_cover_url(url: str) -> str:
    """封面仅允许安全协议或图片 Data URL，拦截脚本协议。"""
    cleaned = url.strip()
    if not cleaned:
        return ""
    lower = cleaned.lower()
    if lower.startswith(("http://", "https://", "data:image/")):
        return cleaned
    raise DomainError("封面链接仅支持 http(s):// 或图片 data:image/ 地址")


def _validate_external_url(url: str, label: str) -> str:
    """外部链接允许常见传输协议或纯文本路径，但严禁脚本或 data 伪协议。

    匹配前剔除控制字符与空白，避免 `java\tscript:` 之类写法绕过黑名单；
    保留原有非 http(s) 下载协议兼容，仅拦截危险伪协议。
    """
    cleaned = url.strip()
    if not cleaned:
        return ""
    probe = re.sub(r"[\x00-\x20]+", "", cleaned)
    if _DANGEROUS_URL_RE.match(probe):
        raise DomainError(f"{label}包含不安全协议")
    return cleaned


def _validate_download_url(url: str) -> str:
    """下载地址校验：允许常见传输协议或纯文本路径，拦截危险伪协议。"""
    return _validate_external_url(url, "下载地址")


def _validate_read_url(url: str) -> str:
    """在线阅读网址校验：与下载地址共用安全校验，拦截危险伪协议。"""
    return _validate_external_url(url, "在线阅读网址")


def _read_url_identity(url: str) -> tuple[str, str] | None:
    """提取外部阅读链接的 host 与识典古籍 bookId，非 http(s) 链接返回 None。"""
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return None
    host = parsed.netloc.lower()
    book_id = ""
    if host.endswith("shidianguji.com"):
        match = re.match(r"^/(?:[a-zA-Z-]{2,8}/)?book/([^/?#]+)", parsed.path)
        if match:
            book_id = match.group(1)
    return host, book_id


def _ensure_read_position_matches_editions(
    session: Session, book_id: int, last_read_url: str
) -> None:
    """续读位置与已有版本入口至少匹配一个同站同书来源，否则拒绝保存。"""
    entry_urls = session.execute(
        select(BookEdition.read_url).where(
            BookEdition.book_id == book_id, BookEdition.read_url != ""
        )
    ).scalars().all()
    identities = [
        identity
        for url in entry_urls
        if (identity := _read_url_identity(url)) is not None
    ]
    if not identities:
        return
    target = _read_url_identity(last_read_url)
    if target is None:
        return
    if not any(
        target[0] == host and target[1] == book_id_part for host, book_id_part in identities
    ):
        raise DomainError("续读位置与版本入口不在同一书籍或站点")


def _derive_title_sort(title: str) -> str:
    """生成书名排序键：剥离书名号与首尾空白，英文忽略首冠词。"""
    cleaned = _BOOK_PUNCT_RE.sub("", title.strip())
    stripped = _LEADING_ARTICLE_RE.sub("", cleaned).strip()
    return (stripped or cleaned).lower()[:191]



def _edition_has_content(edition: BookEditionIn) -> bool:
    """判断内联版本是否填写了实质字段，空对象不创建多余版本行。"""
    return any(
        [
            edition.edition_statement.strip(),
            edition.isbn13.strip(),
            edition.isbn10.strip(),
            edition.publisher.strip(),
            edition.pub_date.strip(),
            edition.page_count is not None,
            edition.format != "",
            edition.download_url.strip(),
            edition.download_note.strip(),
            edition.read_url.strip(),
        ]
    )


def _sync_authors(session: Session, book_id: int, items: list[BookAuthorIn],
                  known: dict[str, int] | None = None) -> str:
    """按人物 ID 和角色重建书目署名并返回排序键；导入批次内可复用本批新建的人物。"""
    session.execute(delete(BookAuthor).where(BookAuthor.book_id == book_id))
    normalized = resolve_authors(session, items, known)
    for idx, item in enumerate(normalized):
        session.add(BookAuthor(book_id=book_id, author_id=item.id, role=item.role, sequence=idx))
    return author_sort(normalized)


def _sync_tags(session: Session, book_id: int, raw_tags: list[str]) -> None:
    """全量同步书目的标签关联，同名标签自动复用。"""
    session.execute(delete(BookTagLink).where(BookTagLink.book_id == book_id))
    seen: set[str] = set()
    for raw in raw_tags:
        name = raw.strip()[:128]
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        tag = session.execute(select(BookTag).where(BookTag.name == name)).scalar_one_or_none()
        if tag is None:
            tag = BookTag(name=name)
            session.add(tag)
            session.flush()
        session.add(BookTagLink(book_id=book_id, tag_id=tag.id))


def _sync_shelves(session: Session, book_id: int, shelf_ids: list[int]) -> None:
    """全量同步书目所属专题书架，忽略不存在的专题 ID。"""
    session.execute(delete(BookShelfLink).where(BookShelfLink.book_id == book_id))
    unique_ids = list(dict.fromkeys(shelf_ids))
    if not unique_ids:
        return
    valid_ids = set(
        session.execute(select(BookShelf.id).where(BookShelf.id.in_(unique_ids))).scalars().all()
    )
    for sid in unique_ids:
        if sid in valid_ids:
            session.add(BookShelfLink(book_id=book_id, shelf_id=sid))


def _create_edition_row(session: Session, book_id: int, payload: BookEditionIn) -> BookEdition:
    """在当前事务内写入一条载体版本记录。"""
    edition = BookEdition(
        book_id=book_id,
        edition_statement=payload.edition_statement.strip(),
        isbn13=payload.isbn13.strip(),
        isbn10=payload.isbn10.strip(),
        publisher=payload.publisher.strip(),
        pub_date=payload.pub_date.strip(),
        page_count=payload.page_count,
        format=payload.format,
        download_url=_validate_download_url(payload.download_url),
        download_note=payload.download_note.strip(),
        read_url=_validate_read_url(payload.read_url),
    )
    session.add(edition)
    session.flush()
    return edition


def _get_book_or_404(session: Session, book_id: int) -> Book:
    book = session.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    return book


def collect_shelf_descendants(session: Session, root_id: int) -> list[int]:
    """收集指定专题及其所有子孙专题主键，用于按树形专题检索书目。"""
    rows = session.execute(select(BookShelf.id, BookShelf.parent_id)).all()
    children_map: dict[int | None, list[int]] = defaultdict(list)
    exists_flag = False
    for sid, pid in rows:
        if sid == root_id:
            exists_flag = True
        children_map[pid].append(sid)
    if not exists_flag:
        return []
    result: list[int] = []
    stack = [root_id]
    while stack:
        curr = stack.pop()
        result.append(curr)
        stack.extend(children_map.get(curr, []))
    return result


def _load_book_relations(
    session: Session, book_ids: list[int]
) -> tuple[
    dict[int, list[BookAuthorOut]],
    dict[int, list[BookTagOut]],
    dict[int, list[BookShelfOut]],
    dict[int, list[BookEditionOut]],
    dict[int, list[BookChapterSummaryOut]],
]:
    """批量加载作者、标签、专题、版本与章节目录（不含正文），避免列表页 N+1 查询。"""
    authors_map: dict[int, list[BookAuthorOut]] = defaultdict(list)
    tags_map: dict[int, list[BookTagOut]] = defaultdict(list)
    shelves_map: dict[int, list[BookShelfOut]] = defaultdict(list)
    editions_map: dict[int, list[BookEditionOut]] = defaultdict(list)
    chapters_map: dict[int, list[BookChapterSummaryOut]] = defaultdict(list)
    if not book_ids:
        return authors_map, tags_map, shelves_map, editions_map, chapters_map

    author_rows = session.execute(
        select(BookAuthor, Author)
        .join(Author, BookAuthor.author_id == Author.id)
        .where(BookAuthor.book_id.in_(book_ids))
        .order_by(BookAuthor.sequence.asc(), BookAuthor.id.asc())
    ).all()
    for link, author in author_rows:
        role: AuthorRole = link.role if link.role in _VALID_ROLES else "author"  # type: ignore[assignment]
        authors_map[link.book_id].append(
            BookAuthorOut(id=author.id, name=author.name, role=role, sequence=link.sequence)
        )

    tag_rows = session.execute(
        select(BookTagLink.book_id, BookTag)
        .join(BookTag, BookTagLink.tag_id == BookTag.id)
        .where(BookTagLink.book_id.in_(book_ids))
        .order_by(BookTag.name.asc())
    ).all()
    for book_id, tag in tag_rows:
        tags_map[book_id].append(BookTagOut(id=tag.id, name=tag.name))

    shelf_rows = session.execute(
        select(BookShelfLink.book_id, BookShelf)
        .join(BookShelf, BookShelfLink.shelf_id == BookShelf.id)
        .where(BookShelfLink.book_id.in_(book_ids))
        .order_by(BookShelf.sort_order.asc(), BookShelf.id.asc())
    ).all()
    for book_id, shelf in shelf_rows:
        shelves_map[book_id].append(
            BookShelfOut(
                id=shelf.id,
                parent_id=shelf.parent_id,
                name=shelf.name,
                description=shelf.description,
                sort_order=shelf.sort_order,
            )
        )

    edition_rows = session.execute(
        select(BookEdition)
        .where(BookEdition.book_id.in_(book_ids))
        .order_by(BookEdition.id.asc())
    ).scalars().all()
    for ed in edition_rows:
        editions_map[ed.book_id].append(BookEditionOut.model_validate(ed, from_attributes=True))

    for entry in _directory(session, book_ids):
        chapters_map[entry.book_id].append(entry)

    return authors_map, tags_map, shelves_map, editions_map, chapters_map


def _to_summary(
    book: Book,
    authors: list[BookAuthorOut],
    tags: list[BookTagOut],
    shelves: list[BookShelfOut],
    editions: list[BookEditionOut],
    chapters: list[BookChapterSummaryOut],
) -> BookSummaryOut:
    status: ReadingStatus = (
        book.reading_status
        if book.reading_status in ("want_to_read", "reading", "read", "on_hold")
        else "want_to_read"
    )
    return BookSummaryOut(
        id=book.id,
        title=book.title,
        subtitle=book.subtitle,
        cover_url=book.cover_url,
        reading_status=status,
        rating=book.rating,
        series=book.series,
        series_index=book.series_index,
        authors=authors,
        tags=tags,
        shelves=shelves,
        edition_count=len(editions),
        has_download=any(bool(ed.download_url) for ed in editions),
        chapter_count=len(chapters),
        total_words=sum(ch.word_count for ch in chapters),
        deleted_at=book.deleted_at,
        created_at=book.created_at,
        updated_at=book.updated_at,
    )


def book_to_detail(session: Session, book: Book) -> BookDetailOut:
    """组装单本书目完整详情（含章节目录，不含正文）。"""
    authors_map, tags_map, shelves_map, editions_map, chapters_map = _load_book_relations(
        session, [book.id]
    )
    chapters = chapters_map.get(book.id, [])
    summary = _to_summary(
        book,
        authors_map.get(book.id, []),
        tags_map.get(book.id, []),
        shelves_map.get(book.id, []),
        editions_map.get(book.id, []),
        chapters,
    )
    return BookDetailOut(
        **summary.model_dump(),
        original_title=book.original_title,
        language=book.language,
        description=book.description,
        started_at=book.started_at,
        finished_at=book.finished_at,
        last_read_url=book.last_read_url,
        last_read_label=book.last_read_label,
        chapters=chapters,
        editions=editions_map.get(book.id, []),
    )


def list_books(session: Session, filters: BookFilterRequest) -> tuple[list[BookSummaryOut], int]:
    """按专题范围、书目分面、关键词与排序分页查询书目。"""
    conditions = []
    if filters.deleted:
        conditions.append(Book.deleted_at.is_not(None))
    else:
        conditions.append(Book.deleted_at.is_(None))

    if filters.shelf_id is not None:
        desc_ids = collect_shelf_descendants(session, filters.shelf_id)
        if not desc_ids:
            return [], 0
        conditions.append(
            exists(
                select(BookShelfLink.id).where(
                    BookShelfLink.book_id == Book.id,
                    BookShelfLink.shelf_id.in_(desc_ids),
                )
            )
        )
    elif filters.unfiled_only:
        conditions.append(~exists(select(BookShelfLink.id).where(BookShelfLink.book_id == Book.id)))

    if filters.has_download:
        conditions.append(
            exists(
                select(BookEdition.id).where(
                    BookEdition.book_id == Book.id, BookEdition.download_url != ""
                )
            )
        )
    if filters.reading_status is not None:
        conditions.append(Book.reading_status == filters.reading_status)
    if filters.min_rating is not None:
        conditions.append(Book.rating.is_not(None), Book.rating >= filters.min_rating)
    if filters.tag_id is not None:
        conditions.append(
            exists(
                select(BookTagLink.id).where(
                    BookTagLink.book_id == Book.id, BookTagLink.tag_id == filters.tag_id
                )
            )
        )
    if filters.author_id is not None:
        conditions.append(
            exists(
                select(BookAuthor.id).where(
                    BookAuthor.book_id == Book.id, BookAuthor.author_id == filters.author_id
                )
            )
        )
    if filters.format is not None and filters.format != "":
        conditions.append(
            exists(
                select(BookEdition.id).where(
                    BookEdition.book_id == Book.id, BookEdition.format == filters.format
                )
            )
        )
    kw = filters.keyword.strip()
    if kw:
        like = f"%{kw}%"
        conditions.append(
            or_(
                Book.title.ilike(like),
                Book.subtitle.ilike(like),
                Book.original_title.ilike(like),
                Book.series.ilike(like),
                Book.description.ilike(like),
                exists(
                    select(BookAuthor.id)
                    .join(Author, BookAuthor.author_id == Author.id)
                    .where(BookAuthor.book_id == Book.id, Author.name.ilike(like))
                ),
                exists(
                    select(BookEdition.id).where(
                        BookEdition.book_id == Book.id,
                        or_(BookEdition.isbn13.ilike(like), BookEdition.isbn10.ilike(like)),
                    )
                ),
            )
        )

    total = session.execute(select(func.count(Book.id)).where(*conditions)).scalar_one()

    sort_col_map = {
        "updated_at": Book.updated_at,
        "created_at": Book.created_at,
        "title_sort": Book.title_sort,
        "author_sort": Book.author_sort,
        "rating": Book.rating,
    }
    sort_col = sort_col_map[filters.sort_by]
    primary_order = sort_col.asc() if filters.order == "asc" else sort_col.desc()
    tie_order = Book.id.asc() if filters.order == "asc" else Book.id.desc()

    offset = (filters.page - 1) * filters.page_size
    books = (
        session.execute(
            select(Book)
            .where(*conditions)
            .order_by(primary_order, tie_order)
            .offset(offset)
            .limit(filters.page_size)
        )
        .scalars()
        .all()
    )

    book_ids = [b.id for b in books]
    authors_map, tags_map, shelves_map, editions_map, chapters_map = _load_book_relations(
        session, book_ids
    )
    items = [
        _to_summary(
            b,
            authors_map.get(b.id, []),
            tags_map.get(b.id, []),
            shelves_map.get(b.id, []),
            editions_map.get(b.id, []),
            chapters_map.get(b.id, []),
        )
        for b in books
    ]
    return items, total


def get_book(session: Session, book_id: int) -> Book:
    """读取单本书目，不存在时抛 404。"""
    return _get_book_or_404(session, book_id)


def get_facets(session: Session) -> BookFacetsOut:
    """统计馆藏与书目分面，专题子树分别去重统计未删除的书目和作品。"""
    all_shelves = (
        session.execute(select(BookShelf).order_by(BookShelf.sort_order.asc(), BookShelf.id.asc()))
        .scalars()
        .all()
    )
    children_map: dict[int | None, list[int]] = defaultdict(list)
    for sh in all_shelves:
        children_map[sh.parent_id].append(sh.id)

    link_rows = session.execute(
        select(BookShelfLink.shelf_id, BookShelfLink.book_id)
        .join(Book, BookShelfLink.book_id == Book.id)
        .where(Book.deleted_at.is_(None))
    ).all()
    direct_books: dict[int, set[int]] = defaultdict(set)
    for sid, bid in link_rows:
        direct_books[sid].add(bid)

    direct_works: dict[int, set[int]] = defaultdict(set)
    for sid, wid in session.execute(
        select(WorkShelf.shelf_id, WorkShelf.work_id).join(Work).where(Work.deleted_at.is_(None))
    ):
        direct_works[sid].add(wid)

    def subtree(sid: int, direct: dict[int, set[int]]) -> set[int]:
        acc = set(direct.get(sid, set()))
        for cid in children_map.get(sid, []):
            acc |= subtree(cid, direct)
        return acc

    shelves_out = [
        BookShelfOut(
            id=sh.id,
            parent_id=sh.parent_id,
            name=sh.name,
            description=sh.description,
            sort_order=sh.sort_order,
            book_count=len(subtree(sh.id, direct_books)),
            work_count=len(subtree(sh.id, direct_works)),
        )
        for sh in all_shelves
    ]

    author_rows = session.execute(
        select(Author.id, Author.name, func.count(func.distinct(BookAuthor.book_id)))
        .join(BookAuthor, Author.id == BookAuthor.author_id)
        .join(Book, BookAuthor.book_id == Book.id)
        .where(Book.deleted_at.is_(None))
        .group_by(Author.id, Author.name)
        .order_by(Author.sort_name.asc(), Author.name.asc())
    ).all()

    tag_rows = session.execute(
        select(BookTag.id, BookTag.name, func.count(func.distinct(BookTagLink.book_id)))
        .join(BookTagLink, BookTag.id == BookTagLink.tag_id)
        .join(Book, BookTagLink.book_id == Book.id)
        .where(Book.deleted_at.is_(None))
        .group_by(BookTag.id, BookTag.name)
        .order_by(BookTag.name.asc())
    ).all()

    status_rows = session.execute(
        select(Book.reading_status, func.count(Book.id))
        .where(Book.deleted_at.is_(None))
        .group_by(Book.reading_status)
    ).all()

    total_books = session.execute(
        select(func.count(Book.id)).where(Book.deleted_at.is_(None))
    ).scalar_one()
    reading_count = session.execute(
        select(func.count(Book.id)).where(
            Book.deleted_at.is_(None), Book.reading_status == "reading"
        )
    ).scalar_one()
    unfiled_count = session.execute(
        select(func.count(Book.id)).where(
            Book.deleted_at.is_(None),
            ~exists(select(BookShelfLink.id).where(BookShelfLink.book_id == Book.id)),
        )
    ).scalar_one()
    download_count = session.execute(
        select(func.count(Book.id)).where(
            Book.deleted_at.is_(None),
            exists(
                select(BookEdition.id).where(
                    BookEdition.book_id == Book.id, BookEdition.download_url != ""
                )
            ),
        )
    ).scalar_one()
    deleted_count = session.execute(
        select(func.count(Book.id)).where(Book.deleted_at.is_not(None))
    ).scalar_one()

    return BookFacetsOut(
        shelves=shelves_out,
        authors=[FacetItemOut(id=row[0], name=row[1], book_count=row[2]) for row in author_rows],
        tags=[FacetItemOut(id=row[0], name=row[1], book_count=row[2]) for row in tag_rows],
        statuses=[NamedCountOut(value=row[0], book_count=row[1]) for row in status_rows],
        total_books=total_books,
        reading_count=reading_count,
        unfiled_count=unfiled_count,
        download_count=download_count,
        deleted_count=deleted_count,
    )


def create_shelf(session: Session, payload: BookShelfCreateRequest) -> BookShelfOut:
    """新建专题书架。"""
    name = payload.name.strip()
    if not name:
        raise DomainError("专题名称不能为空")
    with session.begin():
        if payload.parent_id is not None:
            parent = session.get(BookShelf, payload.parent_id)
            if parent is None:
                raise NotFoundError("上级专题不存在")
        shelf = BookShelf(
            parent_id=payload.parent_id,
            name=name,
            description=payload.description.strip(),
            sort_order=payload.sort_order,
        )
        session.add(shelf)
        session.flush()
    return BookShelfOut(
        id=shelf.id,
        parent_id=shelf.parent_id,
        name=shelf.name,
        description=shelf.description,
        sort_order=shelf.sort_order,
        book_count=0,
    )


def update_shelf(session: Session, payload: BookShelfUpdateRequest) -> BookShelfOut:
    """更新专题书架，校验父级引用不构成环。"""
    with session.begin():
        shelf = session.get(BookShelf, payload.id)
        if shelf is None:
            raise NotFoundError("专题不存在")
        if payload.name is not None:
            name = payload.name.strip()
            if not name:
                raise DomainError("专题名称不能为空")
            shelf.name = name
        if payload.description is not None:
            shelf.description = payload.description.strip()
        if payload.sort_order is not None:
            shelf.sort_order = payload.sort_order
        if payload.clear_parent:
            shelf.parent_id = None
        elif payload.parent_id is not None:
            if payload.parent_id == shelf.id:
                raise DomainError("不能将专题设为自身的子专题")
            desc = set(collect_shelf_descendants(session, shelf.id))
            if payload.parent_id in desc:
                raise DomainError("不能将专题移动到自身下属子专题中")
            if session.get(BookShelf, payload.parent_id) is None:
                raise NotFoundError("上级专题不存在")
            shelf.parent_id = payload.parent_id
    return BookShelfOut(
        id=shelf.id,
        parent_id=shelf.parent_id,
        name=shelf.name,
        description=shelf.description,
        sort_order=shelf.sort_order,
        book_count=0,
    )


def delete_shelf(session: Session, shelf_id: int) -> None:
    """上提子专题，解除书籍和作品的专题关联，保留两类内容。"""
    with session.begin():
        shelf = session.get(BookShelf, shelf_id)
        if shelf is None:
            raise NotFoundError("专题不存在")
        session.execute(
            update(BookShelf)
            .where(BookShelf.parent_id == shelf.id)
            .values(parent_id=shelf.parent_id)
        )
        session.execute(delete(BookShelfLink).where(BookShelfLink.shelf_id == shelf.id))
        session.execute(delete(WorkShelf).where(WorkShelf.shelf_id == shelf.id))
        session.delete(shelf)


def create_book(session: Session, payload: BookCreateRequest) -> Book:
    """创建书目及其作者、标签、专题归属与可选内联版本。"""
    title = payload.title.strip()
    if not title:
        raise DomainError("书名不能为空")
    cover_url = _validate_cover_url(payload.cover_url)

    with session.begin():
        book = Book(
            title=title,
            subtitle=payload.subtitle.strip(),
            original_title=payload.original_title.strip(),
            language=payload.language.strip(),
            description=payload.description.strip(),
            series=payload.series.strip(),
            series_index=payload.series_index,
            cover_url=cover_url,
            title_sort=_derive_title_sort(title),
            reading_status=payload.reading_status,
            rating=payload.rating,
            started_at=payload.started_at,
            finished_at=payload.finished_at,
        )
        session.add(book)
        session.flush()

        book.author_sort = _sync_authors(session, book.id, payload.authors)
        _sync_tags(session, book.id, payload.tags)
        _sync_shelves(session, book.id, payload.shelf_ids)
        if payload.edition is not None and _edition_has_content(payload.edition):
            _create_edition_row(session, book.id, payload.edition)
    return book


def update_book(session: Session, payload: BookUpdateRequest) -> Book:
    """更新书目及可选关联；已进回收站的书目不允许编辑字段。"""
    with session.begin():
        book = _get_book_or_404(session, payload.id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再编辑")

        if payload.title is not None:
            title = payload.title.strip()
            if not title:
                raise DomainError("书名不能为空")
            book.title = title
            book.title_sort = _derive_title_sort(title)
        if payload.subtitle is not None:
            book.subtitle = payload.subtitle.strip()
        if payload.original_title is not None:
            book.original_title = payload.original_title.strip()
        if payload.language is not None:
            book.language = payload.language.strip()
        if payload.description is not None:
            book.description = payload.description.strip()
        if payload.series is not None:
            book.series = payload.series.strip()
        if payload.clear_series_index:
            book.series_index = None
        elif payload.series_index is not None:
            book.series_index = payload.series_index
        if payload.cover_url is not None:
            book.cover_url = _validate_cover_url(payload.cover_url)
        if payload.reading_status is not None:
            book.reading_status = payload.reading_status
        if payload.clear_rating:
            book.rating = None
        elif payload.rating is not None:
            book.rating = payload.rating
        if payload.clear_started_at:
            book.started_at = None
        elif payload.started_at is not None:
            book.started_at = payload.started_at
        if payload.clear_finished_at:
            book.finished_at = None
        elif payload.finished_at is not None:
            book.finished_at = payload.finished_at
        if payload.last_read_url is not None:
            last_read_url = _validate_read_url(payload.last_read_url)
            if last_read_url:
                _ensure_read_position_matches_editions(session, book.id, last_read_url)
            book.last_read_url = last_read_url
        if payload.last_read_label is not None:
            book.last_read_label = payload.last_read_label.strip()

        if payload.authors is not None:
            book.author_sort = _sync_authors(session, book.id, payload.authors)
        if payload.tags is not None:
            _sync_tags(session, book.id, payload.tags)
        if payload.shelf_ids is not None:
            _sync_shelves(session, book.id, payload.shelf_ids)
        book.updated_at = _utcnow()
    return book


def update_book_status(session: Session, payload: BookStatusUpdateRequest) -> Book:
    """快速调整阅读状态或评分。"""
    with session.begin():
        book = _get_book_or_404(session, payload.id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再修改状态")
        if payload.reading_status is not None:
            book.reading_status = payload.reading_status
        if payload.clear_rating:
            book.rating = None
        elif payload.rating is not None:
            book.rating = payload.rating
        book.updated_at = _utcnow()
    return book


def batch_books(session: Session, payload: BookBatchRequest) -> int:
    """单事务批量操作多本书目，返回受影响书籍数量。"""
    ids = list(dict.fromkeys(payload.book_ids))
    with session.begin():
        existing_ids = set(
            session.execute(select(Book.id).where(Book.id.in_(ids))).scalars().all()
        )
        if not existing_ids:
            return 0
        target_ids = [bid for bid in ids if bid in existing_ids]
        now = _utcnow()

        if payload.action == "set_status":
            if payload.reading_status is None:
                raise DomainError("请指定目标阅读状态")
            session.execute(
                update(Book)
                .where(Book.id.in_(target_ids), Book.deleted_at.is_(None))
                .values(reading_status=payload.reading_status, updated_at=now)
            )
        elif payload.action == "add_shelves":
            valid_shelves = list(
                session.execute(
                    select(BookShelf.id).where(BookShelf.id.in_(payload.shelf_ids))
                ).scalars().all()
            )
            for bid in target_ids:
                current_shelves = set(
                    session.execute(
                        select(BookShelfLink.shelf_id).where(BookShelfLink.book_id == bid)
                    ).scalars().all()
                )
                for sid in valid_shelves:
                    if sid not in current_shelves:
                        session.add(BookShelfLink(book_id=bid, shelf_id=sid))
        elif payload.action == "remove_shelves":
            if payload.shelf_ids:
                session.execute(
                    delete(BookShelfLink).where(
                        BookShelfLink.book_id.in_(target_ids),
                        BookShelfLink.shelf_id.in_(payload.shelf_ids),
                    )
                )
        elif payload.action == "add_tags":
            tag_ids: list[int] = []
            for raw in payload.tags:
                name = raw.strip()[:128]
                if not name:
                    continue
                tag = session.execute(select(BookTag).where(BookTag.name == name)).scalar_one_or_none()
                if tag is None:
                    tag = BookTag(name=name)
                    session.add(tag)
                    session.flush()
                tag_ids.append(tag.id)
            for bid in target_ids:
                existing_tags = set(
                    session.execute(
                        select(BookTagLink.tag_id).where(BookTagLink.book_id == bid)
                    ).scalars().all()
                )
                for tid in tag_ids:
                    if tid not in existing_tags:
                        session.add(BookTagLink(book_id=bid, tag_id=tid))
        elif payload.action == "delete":
            session.execute(
                update(Book)
                .where(Book.id.in_(target_ids), Book.deleted_at.is_(None))
                .values(deleted_at=now)
            )
        elif payload.action == "restore":
            session.execute(
                update(Book)
                .where(Book.id.in_(target_ids))
                .values(deleted_at=None, updated_at=now)
            )
        elif payload.action == "purge":
            _delete_chapter_links_for_books(session, target_ids)
            session.execute(delete(BookChapter).where(BookChapter.book_id.in_(target_ids)))
            session.execute(delete(BookEdition).where(BookEdition.book_id.in_(target_ids)))
            session.execute(delete(BookAuthor).where(BookAuthor.book_id.in_(target_ids)))
            session.execute(delete(BookTagLink).where(BookTagLink.book_id.in_(target_ids)))
            session.execute(delete(BookShelfLink).where(BookShelfLink.book_id.in_(target_ids)))
            session.execute(delete(Book).where(Book.id.in_(target_ids)))

        return len(target_ids)


def create_edition(session: Session, payload: BookEditionCreateRequest) -> BookEdition:
    """为指定书籍新增载体版本。"""
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再添加版本")
        if not _edition_has_content(payload):
            raise DomainError("请至少填写一项版本信息、下载地址或在线阅读网址")
        edition = _create_edition_row(session, book.id, payload)
        book.updated_at = _utcnow()
    return edition


def update_edition(session: Session, payload: BookEditionUpdateRequest) -> BookEdition:
    """更新指定版本信息。"""
    with session.begin():
        edition = session.get(BookEdition, payload.id)
        if edition is None:
            raise NotFoundError("版本记录不存在")
        book = _get_book_or_404(session, edition.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再编辑版本")

        if payload.edition_statement is not None:
            edition.edition_statement = payload.edition_statement.strip()
        if payload.isbn13 is not None:
            edition.isbn13 = payload.isbn13.strip()
        if payload.isbn10 is not None:
            edition.isbn10 = payload.isbn10.strip()
        if payload.publisher is not None:
            edition.publisher = payload.publisher.strip()
        if payload.pub_date is not None:
            edition.pub_date = payload.pub_date.strip()
        if payload.clear_page_count:
            edition.page_count = None
        elif payload.page_count is not None:
            edition.page_count = payload.page_count
        if payload.format is not None:
            edition.format = payload.format
        if payload.download_url is not None:
            edition.download_url = _validate_download_url(payload.download_url)
        if payload.download_note is not None:
            edition.download_note = payload.download_note.strip()
        if payload.read_url is not None:
            edition.read_url = _validate_read_url(payload.read_url)
        edition.updated_at = _utcnow()
        book.updated_at = _utcnow()
    return edition


def delete_edition(session: Session, edition_id: int) -> None:
    """物理删除单条版本记录。"""
    with session.begin():
        edition = session.get(BookEdition, edition_id)
        if edition is None:
            raise NotFoundError("版本记录不存在")
        book = _get_book_or_404(session, edition.book_id)
        session.delete(edition)
        book.updated_at = _utcnow()


def soft_delete_book(session: Session, book_id: int) -> None:
    """软删除书籍，移入书库回收站。"""
    with session.begin():
        book = _get_book_or_404(session, book_id)
        if book.deleted_at is None:
            book.deleted_at = _utcnow()


def restore_book(session: Session, book_id: int) -> Book:
    """从回收站恢复书籍。"""
    with session.begin():
        book = _get_book_or_404(session, book_id)
        book.deleted_at = None
        book.updated_at = _utcnow()
    return book


def purge_book(session: Session, book_id: int) -> None:
    """彻底删除书籍及其章节、版本、专题、作者与标签绑定。"""
    with session.begin():
        book = _get_book_or_404(session, book_id)
        _delete_chapter_links_for_books(session, [book.id])
        session.execute(delete(BookChapter).where(BookChapter.book_id == book.id))
        session.execute(delete(BookEdition).where(BookEdition.book_id == book.id))
        session.execute(delete(BookAuthor).where(BookAuthor.book_id == book.id))
        session.execute(delete(BookTagLink).where(BookTagLink.book_id == book.id))
        session.execute(delete(BookShelfLink).where(BookShelfLink.book_id == book.id))
        session.delete(book)


def list_chapters(session: Session, book_id: int) -> list[BookChapterSummaryOut]:
    """返回指定书籍的章节目录（不含正文）。"""
    _get_book_or_404(session, book_id)
    return _directory(session, [book_id])


def _directory(session: Session, book_ids: list[int]) -> list[BookChapterSummaryOut]:
    """引用只读取文本字数，不在章节复制正文；已移入章节回收站的记录不进入目录。"""
    rows = session.execute(
        select(
            BookChapter.id, BookChapter.book_id, BookChapter.title, BookChapter.text_id,
            func.coalesce(WorkText.word_count, BookChapter.word_count).label("word_count"),
            BookChapter.sort_order, BookChapter.updated_at,
        ).outerjoin(WorkText, WorkText.id == BookChapter.text_id)
        .where(BookChapter.book_id.in_(book_ids), BookChapter.deleted_at.is_(None))
        .order_by(BookChapter.sort_order, BookChapter.id)
    ).mappings()
    return [BookChapterSummaryOut.model_validate(row) for row in rows]


def _normalize_chapter_content(chapter: BookChapter) -> list[outline.Heading]:
    """按文档同一规则为普通章正文注入小节锚点并返回大纲；收录项无自有正文，不处理。"""
    if chapter.text_id is not None or not chapter.content.strip():
        return []
    normalized, headings = outline.normalize(chapter.content)
    chapter.content = normalized
    return headings


def _delete_chapter_links_for_books(session: Session, book_ids: list[int]) -> None:
    """清除指定书籍下各章节的软链接；批量删章不经过 ORM 级联，须先显式清理。"""
    chapter_ids = select(BookChapter.id).where(BookChapter.book_id.in_(book_ids))
    session.execute(delete(BookChapterLink).where(BookChapterLink.chapter_id.in_(chapter_ids)))


def _refresh_chapter_links(
    session: Session, chapter: BookChapter, headings: list[outline.Heading]
) -> None:
    """标题或正文保存后刷新本章软链接快照：章级取章名，节级按锚点取新标题，找不到的保留旧快照。"""
    titles = {h.anchor: h.title for h in headings}
    for link in session.scalars(
        select(BookChapterLink).where(BookChapterLink.chapter_id == chapter.id)
    ):
        if link.anchor is None:
            link.title = chapter.title[:255]
        elif link.anchor in titles:
            link.title = titles[link.anchor][:255]


def _read_chapter_detail(session: Session, chapter_id: int) -> BookChapterDetailOut:
    """读取单章正文、小节锚点与字数；调用方持有事务边界。"""
    chapter = session.get(BookChapter, chapter_id)
    if chapter is None or chapter.deleted_at is not None:
        raise NotFoundError("章节不存在")
    headings = _normalize_chapter_content(chapter)
    result = BookChapterDetailOut.model_validate(chapter, from_attributes=True)
    result.headings = [
        BookChapterHeadingOut(anchor=h.anchor, level=h.level, title=h.title) for h in headings
    ]
    if chapter.text_id is not None:
        version = session.get(WorkText, chapter.text_id)
        if version is None:
            raise NotFoundError("收录的文本不存在")
        result.content = version.content
        result.word_count = version.word_count
    return result


def get_chapter_detail(session: Session, chapter_id: int) -> BookChapterDetailOut:
    """按需读取普通章；引用项从指定文本版本取得正文与字数，保留书内标题。

    普通章首次读取时回填缺失的小节锚点，使已有章节可直接挂小节链接；
    若调用方已开启事务（如创建/更新章节后的回读），沿用当前事务，不再重复 begin。
    """
    if session.in_transaction():
        return _read_chapter_detail(session, chapter_id)
    with session.begin():
        return _read_chapter_detail(session, chapter_id)


def create_chapter(session: Session, payload: BookChapterCreateRequest) -> BookChapterDetailOut:
    """创建普通章节或引用未删除作品的指定文本版本，并更新书目修改时间。"""
    title = payload.title.strip()
    if not title:
        raise DomainError("章节标题不能为空")
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再编辑章节")
        if payload.sort_order is None:
            max_order = session.execute(
                select(func.coalesce(func.max(BookChapter.sort_order), -1)).where(
                    BookChapter.book_id == book.id
                )
            ).scalar_one()
            next_order = int(max_order) + 1
        else:
            next_order = payload.sort_order
        if payload.text_id is not None:
            if payload.content:
                raise DomainError("收录作品不能同时写入章节正文")
            if session.scalar(select(WorkText.id).join(Work).where(
                WorkText.id == payload.text_id, Work.deleted_at.is_(None)
            ).with_for_update()) is None:
                raise DomainError("请选择有效的作品文本")
        content = payload.content
        if payload.text_id is None:
            content, _ = outline.normalize(payload.content)
        chapter = BookChapter(
            book_id=book.id,
            text_id=payload.text_id,
            title=title,
            content=content,
            word_count=count_words(content),
            sort_order=next_order,
        )
        session.add(chapter)
        session.flush()
        book.updated_at = _utcnow()
    return get_chapter_detail(session, chapter.id)


def update_chapter(session: Session, payload: BookChapterUpdateRequest) -> BookChapterDetailOut:
    """更新标题与排序；正文按文档规则注入小节锚点并刷新软链接快照，引用项拒绝正文写入。"""
    with session.begin():
        chapter = session.get(BookChapter, payload.id)
        if chapter is None:
            raise NotFoundError("章节不存在")
        if chapter.deleted_at is not None:
            raise DomainError("章节已在回收站，请先恢复")
        book = _get_book_or_404(session, chapter.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再编辑章节")
        if payload.title is not None:
            title = payload.title.strip()
            if not title:
                raise DomainError("章节标题不能为空")
            chapter.title = title
        if payload.content is not None:
            if chapter.text_id is not None:
                raise DomainError("请在作品中编辑共享正文")
            chapter.content = payload.content
        if payload.content is not None or payload.title is not None:
            headings = _normalize_chapter_content(chapter)
            if payload.content is not None:
                chapter.word_count = count_words(chapter.content)
            _refresh_chapter_links(session, chapter, headings)
        if payload.sort_order is not None:
            chapter.sort_order = payload.sort_order
        chapter.updated_at = _utcnow()
        book.updated_at = _utcnow()
    return get_chapter_detail(session, chapter.id)


def delete_chapter(session: Session, chapter_id: int) -> None:
    """删除目录项：普通章移入章节回收站（正文与软链接保留，可恢复）；收录项直接解除收录。"""
    with session.begin():
        chapter = session.get(BookChapter, chapter_id)
        if chapter is None:
            raise NotFoundError("章节不存在")
        if chapter.deleted_at is not None:
            raise DomainError("章节已在回收站")
        book = _get_book_or_404(session, chapter.book_id)
        now = _utcnow()
        if chapter.text_id is not None:
            session.execute(delete(BookChapterLink).where(BookChapterLink.chapter_id == chapter.id))
            session.delete(chapter)
        else:
            chapter.deleted_at = now
            chapter.updated_at = now
        book.updated_at = now


def delete_chapters(session: Session, payload: BookChapterBatchRequest) -> BookChapterBatchResultOut:
    """批量删除目录项：普通章移入章节回收站，收录项解除收录；整批校验通过才写入。"""
    ids = list(dict.fromkeys(payload.ids))
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再编辑章节")
        rows = session.scalars(
            select(BookChapter).where(
                BookChapter.book_id == book.id,
                BookChapter.id.in_(ids),
                BookChapter.deleted_at.is_(None),
            )
        ).all()
        if len(rows) != len(ids):
            raise DomainError("章节列表已变化，请刷新后重试")
        now = _utcnow()
        soft_deleted = 0
        unlinked = 0
        for chapter in rows:
            if chapter.text_id is not None:
                session.execute(delete(BookChapterLink).where(BookChapterLink.chapter_id == chapter.id))
                session.delete(chapter)
                unlinked += 1
            else:
                chapter.deleted_at = now
                chapter.updated_at = now
                soft_deleted += 1
        book.updated_at = now
    return BookChapterBatchResultOut(deleted=soft_deleted, unlinked=unlinked)


def list_deleted_chapters(session: Session, book_id: int) -> list[BookChapterSummaryOut]:
    """返回指定书籍的章节回收站（仅软删除的普通章），按删除时间倒序。"""
    _get_book_or_404(session, book_id)
    rows = session.execute(
        select(
            BookChapter.id, BookChapter.book_id, BookChapter.text_id, BookChapter.title,
            BookChapter.word_count, BookChapter.sort_order, BookChapter.updated_at,
            BookChapter.deleted_at,
        )
        .where(BookChapter.book_id == book_id, BookChapter.deleted_at.is_not(None))
        .order_by(BookChapter.deleted_at.desc(), BookChapter.id.desc())
    ).mappings()
    return [BookChapterSummaryOut.model_validate(row) for row in rows]


def restore_chapters(session: Session, payload: BookChapterBatchRequest) -> dict[str, int]:
    """从章节回收站恢复所选章节；保留原 sort_order 回到目录原相对位置。"""
    ids = list(dict.fromkeys(payload.ids))
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再操作章节")
        rows = session.scalars(
            select(BookChapter).where(
                BookChapter.book_id == book.id,
                BookChapter.id.in_(ids),
                BookChapter.deleted_at.is_not(None),
            )
        ).all()
        if len(rows) != len(ids):
            raise DomainError("回收站章节已变化，请刷新后重试")
        now = _utcnow()
        for chapter in rows:
            chapter.deleted_at = None
            chapter.updated_at = now
        book.updated_at = now
        restored = len(rows)
    return {"restored": restored}


def purge_chapters(session: Session, payload: BookChapterBatchRequest) -> dict[str, int]:
    """彻底删除章节回收站中的章节及其软链接，不可恢复。"""
    ids = list(dict.fromkeys(payload.ids))
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        rows = session.scalars(
            select(BookChapter).where(
                BookChapter.book_id == book.id,
                BookChapter.id.in_(ids),
                BookChapter.deleted_at.is_not(None),
            )
        ).all()
        if len(rows) != len(ids):
            raise DomainError("回收站章节已变化，请刷新后重试")
        chapter_ids = [chapter.id for chapter in rows]
        session.execute(delete(BookChapterLink).where(BookChapterLink.chapter_id.in_(chapter_ids)))
        session.execute(delete(BookChapter).where(BookChapter.id.in_(chapter_ids)))
        book.updated_at = _utcnow()
        purged = len(rows)
    return {"purged": purged}


def reorder_chapters(session: Session, payload: BookChapterReorderRequest) -> None:
    """按提交的章节主键列表重排顺序；回收站章节不参与目录顺序校验。"""
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        existing_ids = set(
            session.execute(
                select(BookChapter.id).where(
                    BookChapter.book_id == book.id, BookChapter.deleted_at.is_(None)
                )
            )
            .scalars()
            .all()
        )
        if set(payload.chapter_ids) != existing_ids or len(payload.chapter_ids) != len(existing_ids):
            raise DomainError("章节列表已变化，请刷新后再排序")
        for idx, cid in enumerate(payload.chapter_ids):
            session.execute(
                update(BookChapter)
                .where(BookChapter.id == cid, BookChapter.book_id == book.id)
                .values(sort_order=idx)
            )
        book.updated_at = _utcnow()


# 与 models.BookChapter.content 的 MySQL MEDIUMTEXT（16,777,215 字节）留出余量；
# 拆章规则未命中时整本书会落成单章，必须在写库前给出明确拒绝。
MAX_CHAPTER_CONTENT_BYTES = 16_000_000


def import_chapters(session: Session, payload: BookChapterImportRequest) -> list[BookChapterSummaryOut]:
    """追加普通章或替换全部目录项；替换同时清空章节回收站并解除引用，不删除作品文本。"""
    for idx, item in enumerate(payload.chapters):
        if len(item.content.encode("utf-8")) > MAX_CHAPTER_CONTENT_BYTES:
            label = item.title.strip()[:24] or f"第 {idx + 1} 章"
            raise DomainError(
                f"章节「{label}」正文超过 16 MB 上限，请按标题或章节拆章后导入"
            )
    with session.begin():
        book = _get_book_or_404(session, payload.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再导入文本")
        if payload.replace_existing:
            session.execute(
                delete(BookChapterLink).where(
                    BookChapterLink.chapter_id.in_(
                        select(BookChapter.id).where(BookChapter.book_id == book.id)
                    )
                )
            )
            session.execute(delete(BookChapter).where(BookChapter.book_id == book.id))
            base_order = 0
        else:
            max_order = session.execute(
                select(func.coalesce(func.max(BookChapter.sort_order), -1)).where(
                    BookChapter.book_id == book.id
                )
            ).scalar_one()
            base_order = int(max_order) + 1

        created: list[BookChapter] = []
        for idx, item in enumerate(payload.chapters):
            title = item.title.strip() or f"第 {idx + 1} 章"
            content, _ = outline.normalize(item.content)
            ch = BookChapter(
                book_id=book.id,
                title=title[:255],
                content=content,
                word_count=count_words(content),
                sort_order=base_order + idx,
            )
            session.add(ch)
            created.append(ch)
        session.flush()
        book.updated_at = _utcnow()
    return [
        BookChapterSummaryOut(
            id=ch.id,
            book_id=ch.book_id,
            title=ch.title,
            word_count=ch.word_count,
            sort_order=ch.sort_order,
            updated_at=ch.updated_at,
        )
        for ch in created
    ]


def _link_out(
    session: Session, link: BookChapterLink, anchors: set[str]
) -> BookChapterLinkOut:
    """组装软链接视图：作品被回收站或彻底删除、小节锚点丢失都只标记失效，不改写数据。"""
    work = session.get(Work, link.work_id)
    work_deleted = work is None or work.deleted_at is not None
    section_missing = link.anchor is not None and link.anchor not in anchors
    return BookChapterLinkOut(
        id=link.id,
        chapter_id=link.chapter_id,
        anchor=link.anchor,
        title=link.title,
        work_id=link.work_id,
        work_title=None if work is None else work.title,
        valid=not work_deleted and not section_missing,
        work_deleted=work_deleted,
        section_missing=section_missing,
    )


def list_chapter_links(session: Session, chapter_id: int) -> list[BookChapterLinkOut]:
    """返回章节的软链接列表（含有效性），供阅读器展示与移除。"""
    with session.begin():
        chapter = session.get(BookChapter, chapter_id)
        if chapter is None or chapter.deleted_at is not None:
            raise NotFoundError("章节不存在")
        headings = _normalize_chapter_content(chapter)
        anchors = {h.anchor for h in headings}
        links = session.scalars(
            select(BookChapterLink)
            .where(BookChapterLink.chapter_id == chapter.id)
            .order_by(BookChapterLink.sort_order, BookChapterLink.id)
        ).all()
        return [_link_out(session, link, anchors) for link in links]


def create_chapter_link(session: Session, payload: BookChapterLinkCreateRequest) -> BookChapterLinkOut:
    """在章节或章内小节处单向链接一部未删除的作品；不承载正文，也不影响作品删除。"""
    with session.begin():
        chapter = session.get(BookChapter, payload.chapter_id)
        if chapter is None or chapter.deleted_at is not None:
            raise NotFoundError("章节不存在")
        book = _get_book_or_404(session, chapter.book_id)
        if book.deleted_at is not None:
            raise DomainError("请先从回收站恢复书籍后再编辑章节")
        work = session.get(Work, payload.work_id)
        if work is None or work.deleted_at is not None:
            raise DomainError("请选择有效的作品")
        headings = _normalize_chapter_content(chapter)
        anchors = {h.anchor for h in headings}
        anchor = payload.anchor or None
        if anchor is not None:
            heading = next((h for h in headings if h.anchor == anchor), None)
            if heading is None:
                raise DomainError("所选小节在章节正文中不存在，请刷新后重试")
            title = heading.title[:255]
        else:
            title = chapter.title[:255]
        duplicate = session.scalar(
            select(BookChapterLink.id).where(
                BookChapterLink.chapter_id == chapter.id,
                BookChapterLink.work_id == work.id,
                BookChapterLink.anchor.is_(None) if anchor is None else BookChapterLink.anchor == anchor,
            ).limit(1)
        )
        if duplicate is not None:
            raise DomainError("该位置已链接此作品")
        max_order = session.execute(
            select(func.coalesce(func.max(BookChapterLink.sort_order), -1)).where(
                BookChapterLink.chapter_id == chapter.id
            )
        ).scalar_one()
        link = BookChapterLink(
            chapter_id=chapter.id,
            anchor=anchor,
            work_id=work.id,
            title=title,
            sort_order=int(max_order) + 1,
        )
        session.add(link)
        session.flush()
        return _link_out(session, link, anchors)


def delete_chapter_link(session: Session, link_id: int) -> None:
    """移除一条软链接；不影响章节正文与作品。"""
    with session.begin():
        link = session.get(BookChapterLink, link_id)
        if link is None:
            raise NotFoundError("链接不存在")
        session.delete(link)


def import_books(session: Session, payload: BookImportRequest) -> BookImportResultOut:
    """按书逐条提交；可按未删除书名忽略大小写判重，已有姓名须匹配人物编号。"""
    imported: list[dict[str, object]] = []
    skipped: list[dict[str, str]] = []
    failed: list[dict[str, str]] = []
    known_authors: dict[str, int] = {}

    for idx, item in enumerate(payload.items):
        raw_title = item.title.strip()
        label = raw_title or f"第 {idx + 1} 条"
        try:
            if not raw_title:
                raise DomainError("书名不能为空")
            if payload.skip_existing:
                with session.begin():
                    dup = session.execute(
                        select(Book.id).where(
                            Book.deleted_at.is_(None),
                            func.lower(Book.title) == raw_title.lower(),
                        )
                    ).first()
                if dup is not None:
                    skipped.append({"title": label, "reason": "书库中已存在同名书籍"})
                    continue

            normalized_authors = [
                BookAuthorIn(name=a.strip(), role="author") if isinstance(a, str) else a
                for a in item.authors
            ]
            cover_url = _validate_cover_url(item.cover_url)
            created_authors: dict[str, int] = {}

            with session.begin():
                book = Book(
                    title=raw_title,
                    subtitle=item.subtitle.strip(),
                    original_title=item.original_title.strip(),
                    language=item.language.strip(),
                    description=item.description.strip(),
                    series=item.series.strip(),
                    series_index=item.series_index,
                    cover_url=cover_url,
                    title_sort=_derive_title_sort(raw_title),
                    reading_status=item.reading_status,
                    rating=item.rating,
                    started_at=item.started_at,
                    finished_at=item.finished_at,
                )
                session.add(book)
                session.flush()
                book.author_sort = _sync_authors(session, book.id, normalized_authors, created_authors)
                _sync_tags(session, book.id, item.tags)
                _sync_shelves(session, book.id, item.shelf_ids)
                for ed in item.editions:
                    if _edition_has_content(ed):
                        _create_edition_row(session, book.id, ed)
                imported.append({"id": book.id, "title": book.title})
            known_authors.update(created_authors)
        except DomainError as exc:
            failed.append({"title": label, "reason": exc.public_message})

    return BookImportResultOut(imported=imported, skipped=skipped, failed=failed)
