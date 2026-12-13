"""统一解析署名身份，聚合创作、编著与收录来源。"""

from collections import defaultdict

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from .author_schemas import Identity, Profile, Search
from .models import Author, Book, BookAuthor, BookChapter, Work, WorkAuthor, WorkText
from .schemas import BookAuthorIn


def author_sort(items: list[BookAuthorIn]) -> str:
    if not items:
        return ""
    name = next((x.name for x in items if x.role == "author"), items[0].name)
    return name.lower()[:191]


def resolve_authors(db: Session, items: list[BookAuthorIn],
                    known: dict[str, int] | None = None) -> list[BookAuthorIn]:
    """姓名不是身份；导入批次内仅复用本批新建的作者，批次外遇已有姓名必须显式选择。"""
    result: list[BookAuthorIn] = []
    seen: set[tuple[int, str]] = set()
    for item in items:
        name = item.name.strip()
        if item.id is not None:
            person = db.get(Author, item.id)
            if person is None or person.name != name:
                raise DomainError(f"作者 {name} 的编号与姓名不匹配，请重新选择")
        elif known is not None and name in known:
            person = db.get(Author, known[name])
            if person is None:
                raise DomainError(f"作者 {name} 已不存在，请重新选择")
        else:
            if not name:
                raise DomainError("作者姓名不能为空")
            if db.scalar(select(Author.id).where(Author.name == name).limit(1)):
                raise DomainError(f"已有同名作者 {name}，请指定作者 id 或新建同名人物")
            person = Author(name=name, sort_name=name.lower()[:191])
            db.add(person)
            db.flush()
            if known is not None:
                known[name] = person.id
        key = (person.id, item.role)
        if key not in seen:
            result.append(BookAuthorIn(id=person.id, name=person.name, role=item.role))
            seen.add(key)
    return result


def _person(db: Session, key: int) -> Author:
    row = db.get(Author, key)
    if row is None:
        raise NotFoundError("作者不存在")
    return row


def _profile(row: Author) -> dict[str, object]:
    return Profile.model_validate(row, from_attributes=True).model_dump()


def list_author(db: Session, p: Search) -> dict[str, object]:
    term = f"%{p.keyword.strip()}%"
    query = select(Author).where(or_(Author.name.ilike(term), Author.aliases.ilike(term)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Author.sort_name, Author.id)
                      .offset((p.page - 1) * p.page_size).limit(p.page_size))
    return {"items": [_profile(row) for row in rows], "total": total}


def detail_author(db: Session, p: Identity) -> dict[str, object]:
    result = _profile(_person(db, p.id))
    works = select(Work.id, Work.title, Work.kind, WorkAuthor.role).join(WorkAuthor).where(
        WorkAuthor.author_id == p.id, Work.deleted_at.is_(None)
    ).order_by(Work.kind, Work.title)
    books = select(Book.id, Book.title, BookAuthor.role).join(BookAuthor).where(
        BookAuthor.author_id == p.id, Book.deleted_at.is_(None)
    )
    sources = (select(Book.id, Book.title).join(BookChapter).join(WorkText)
               .join(Work).join(WorkAuthor).where(
                   WorkAuthor.author_id == p.id, Work.deleted_at.is_(None), Book.deleted_at.is_(None)
               ).distinct())
    for key, query in (("works", works), ("books", books), ("sources", sources)):
        result[key] = [dict(row) for row in db.execute(query).mappings()]
    return result


def save_author(db: Session, p: Profile) -> dict[str, object]:
    with db.begin():
        row = _person(db, p.id) if p.id else Author()
        previous = row.name
        row.name = p.name.strip()
        if not row.name:
            raise DomainError("姓名不能为空")
        row.sort_name = row.name.lower()[:191]
        row.aliases, row.lifespan, row.bio = p.aliases.strip(), p.lifespan.strip(), p.bio.strip()
        db.add(row)
        db.flush()
        if p.id and previous != row.name:
            ids = select(BookAuthor.book_id).where(BookAuthor.author_id == row.id)
            credits: dict[int, list[BookAuthorIn]] = defaultdict(list)
            for bid, name, role in db.execute(
                select(BookAuthor.book_id, Author.name, BookAuthor.role).join(Author)
                .where(BookAuthor.book_id.in_(ids)).order_by(BookAuthor.sequence)
            ):
                credits[bid].append(BookAuthorIn(name=name, role=role))
            for book in db.scalars(select(Book).where(Book.id.in_(ids))):
                book.author_sort = author_sort(credits[book.id])
        return _profile(row)


def delete_author(db: Session, p: Identity) -> dict[str, int]:
    with db.begin():
        row = _person(db, p.id)
        for link in (BookAuthor, WorkAuthor):
            if db.scalar(select(link.author_id).where(link.author_id == p.id).limit(1)):
                raise DomainError("仍有关联署名，请先解除（含回收站）")
        db.delete(row)
    return {"id": p.id}
