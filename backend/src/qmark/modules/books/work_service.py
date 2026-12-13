"""独立作品及其文本版本；书籍目录持有引用，不拥有作品生命周期。"""

from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.documents.derive import count_words
from .author_service import resolve_authors
from .models import (
    Author, Book, BookChapter, BookShelf, BookTag, Work, WorkAuthor, WorkShelf, WorkTag, WorkText,
)
from .service import collect_shelf_descendants
from .work_schemas import Batch, Draft, Filter, Identity, Import


def _summaries(db: Session, rows: list[Work]) -> list[dict[str, object]]:
    """分页列表只取元数据与收录书目，避免联表放大和逐篇加载正文。"""
    authors: dict[int, list[dict[str, object]]] = {w.id: [] for w in rows}
    tags: dict[int, list[str]] = {w.id: [] for w in rows}
    sources: dict[int, list[dict[str, object]]] = {w.id: [] for w in rows}
    if rows:
        for wid, aid, name, role in db.execute(
            select(WorkAuthor.work_id, Author.id, Author.name, WorkAuthor.role).join(Author)
            .where(WorkAuthor.work_id.in_(list(authors))).order_by(WorkAuthor.sequence)
        ):
            authors[wid].append({"id": aid, "name": name, "role": role})
        for wid, tag in db.execute(
            select(WorkTag.work_id, BookTag.name).join(BookTag)
            .where(WorkTag.work_id.in_(list(tags))).order_by(BookTag.name)
        ):
            tags[wid].append(tag)
        seen: set[tuple[int, int]] = set()
        for wid, bid, title in db.execute(
            select(WorkText.work_id, Book.id, Book.title)
            .join(BookChapter, BookChapter.text_id == WorkText.id)
            .join(Book, Book.id == BookChapter.book_id)
            .where(WorkText.work_id.in_(list(sources)), Book.deleted_at.is_(None))
            .order_by(WorkText.work_id, Book.id)
        ):
            if (wid, bid) in seen:
                continue
            seen.add((wid, bid))
            sources[wid].append({"id": bid, "title": title})
    return [{"id": w.id, "title": w.title, "kind": w.kind, "deleted": w.deleted_at is not None,
             "authors": authors[w.id], "tags": tags[w.id], "sources": sources[w.id]} for w in rows]


def list_work(db: Session, p: Filter) -> dict[str, object]:
    query = select(Work).where(Work.deleted_at.is_not(None) if p.deleted else Work.deleted_at.is_(None))
    if p.keyword.strip():
        query = query.where(Work.title.ilike(f"%{p.keyword.strip()}%"))
    if p.kind.strip():
        query = query.where(Work.kind == p.kind.strip())
    if p.tag.strip():
        query = query.where(Work.id.in_(select(WorkTag.work_id).join(BookTag)
                                        .where(BookTag.name == p.tag.strip())))
    if p.author_id:
        query = query.where(Work.id.in_(select(WorkAuthor.work_id)
                                        .where(WorkAuthor.author_id == p.author_id)))
    if p.book_id:
        query = query.where(Work.id.in_(select(WorkText.work_id).join(BookChapter).join(Book)
                                        .where(Book.id == p.book_id, Book.deleted_at.is_(None))))
    if p.shelf_id:
        ids = collect_shelf_descendants(db, p.shelf_id)
        query = query.where(Work.id.in_(select(WorkShelf.work_id).where(WorkShelf.shelf_id.in_(ids))))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(db.scalars(query.order_by(Work.id.desc()).limit(p.page_size)
                           .offset((p.page - 1) * p.page_size)))
    return {"items": _summaries(db, rows), "total": total}


def detail_work(db: Session, p: Identity) -> dict[str, object]:
    row = db.get(Work, p.id)
    if row is None:
        raise NotFoundError("作品不存在")
    result = _summaries(db, [row])[0]
    result["shelf_ids"] = list(db.scalars(select(WorkShelf.shelf_id).where(WorkShelf.work_id == p.id)))
    result["texts"] = [dict(r) for r in db.execute(
        select(WorkText.id, WorkText.label, WorkText.source, WorkText.content)
        .where(WorkText.work_id == p.id).order_by(WorkText.id)
    ).mappings()]
    result["sources"] = [dict(r) for r in db.execute(
        select(Book.id, Book.title, BookChapter.id.label("chapter_id"), BookChapter.text_id,
               BookChapter.title.label("entry"), Book.deleted_at.is_not(None).label("deleted"))
        .join(BookChapter).join(WorkText).where(WorkText.work_id == p.id)
        .order_by(Book.id, BookChapter.sort_order)
    ).mappings()]
    return result


def _check_unused(db: Session, ids: set[int]) -> None:
    if ids and db.scalar(select(BookChapter.id).where(BookChapter.text_id.in_(ids)).limit(1)):
        raise DomainError("文本仍被书籍收录，请先从目录解除引用（含回收站）")


def _save(db: Session, p: Draft, known: dict[str, int] | None = None) -> int:
    row = db.get(Work, p.id, with_for_update=True) if p.id else Work()
    if row is None or row.deleted_at is not None:
        raise DomainError("作品不存在或已移入回收站")
    row.title, row.kind = p.title.strip(), p.kind.strip()
    if not row.title:
        raise DomainError("篇名不能为空")
    db.add(row)
    db.flush()
    existing = {t.id: t for t in db.scalars(
        select(WorkText).where(WorkText.work_id == row.id).with_for_update()
    )}
    for item in p.texts:
        version = existing.pop(item.id, None) if item.id else WorkText(work_id=row.id)
        if version is None:
            raise DomainError("文本编号重复或不属于该作品")
        version.label, version.source = item.label.strip(), item.source.strip()
        version.content = item.content
        version.word_count = count_words(item.content)
        db.add(version)
    _check_unused(db, set(existing))
    for obsolete in existing.values():
        db.delete(obsolete)
    for table in (WorkAuthor, WorkShelf, WorkTag):
        db.execute(delete(table).where(table.work_id == row.id))
    for index, person in enumerate(resolve_authors(db, p.authors, known)):
        db.add(WorkAuthor(work_id=row.id, author_id=person.id, sequence=index, role=person.role))
    shelves = set(p.shelf_ids)
    if shelves != set(db.scalars(select(BookShelf.id).where(BookShelf.id.in_(shelves)))):
        raise DomainError("专题已移除，请刷新后重新选择")
    for sid in shelves:
        db.add(WorkShelf(work_id=row.id, shelf_id=sid))
    tag_ids: set[int] = set()
    for name in {s.strip() for s in p.tags if s.strip()}:
        if len(name) > 128:
            raise DomainError("标签长度不能超过 128 字")
        tag = db.scalar(select(BookTag).where(func.lower(BookTag.name) == name.lower()))
        if tag is None:
            tag = BookTag(name=name)
            db.add(tag)
            db.flush()
        tag_ids.add(tag.id)
    for tid in tag_ids:
        db.add(WorkTag(work_id=row.id, tag_id=tid))
    return row.id


def save_work(db: Session, p: Draft) -> dict[str, int]:
    with db.begin():
        return {"id": _save(db, p)}


def import_work(db: Session, p: Import) -> dict[str, object]:
    """逐篇提交，导入不得覆盖已存在的作品。"""
    imported: list[int] = []
    failed: list[dict[str, object]] = []
    known_authors: dict[str, int] = {}
    for index, draft in enumerate(p.items):
        try:
            created_authors: dict[str, int] = {}
            with db.begin():
                if draft.id:
                    raise DomainError("导入仅允许新增作品")
                key = _save(db, draft, created_authors)
            known_authors.update(created_authors)
            imported.append(key)
        except DomainError as error:
            failed.append({"index": index, "reason": error.public_message})
    return {"imported": imported, "failed": failed}


def batch_work(db: Session, p: Batch) -> dict[str, int]:
    with db.begin():
        ids = set(p.ids)
        rows = list(db.scalars(select(Work).where(Work.id.in_(ids)).with_for_update()))
        if len(rows) != len(ids) or any((w.deleted_at is None) != (p.action == "delete") for w in rows):
            raise DomainError("作品状态已变化，请刷新列表")
        if p.action == "purge":
            versions = set(db.scalars(
                select(WorkText.id).where(WorkText.work_id.in_(ids)).with_for_update()
            ))
            _check_unused(db, versions)
            for table in (WorkAuthor, WorkShelf, WorkTag, WorkText):
                db.execute(delete(table).where(table.work_id.in_(ids)))
            for row in rows:
                db.delete(row)
        else:
            for row in rows:
                row.deleted_at = datetime.now(timezone.utc) if p.action == "delete" else None
    return {"count": len(ids)}
