"""文档业务用例：CRUD、导入、章节大纲同步与回收站。"""

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.categories.models import Category
from qmark.modules.documents import derive, outline
from qmark.modules.documents.models import Document, DocumentRevision
from qmark.modules.documents.schemas import (
    DocumentCreateRequest,
    DocumentFilterRequest,
    DocumentOut,
    DocumentSummary,
    DocumentUpdateRequest,
    RevisionDetailOut,
    RevisionOut,
)

MAX_IMPORT_BYTES = 2 * 1024 * 1024
# 每篇文档保留的历史版本数，超出后丢弃最旧的副本。
REVISION_KEEP = 30


def _utcnow() -> datetime:
    """与 SQLite CURRENT_TIMESTAMP 保持一致：写入无时区的 UTC 时间。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _to_out(document: Document) -> DocumentOut:
    """把 ORM 文档转换为详情响应模型，解析大纲快照。"""
    return DocumentOut(
        id=document.id,
        category_id=document.category_id,
        title=document.title,
        content=document.content,
        excerpt=document.excerpt,
        word_count=document.word_count,
        headings=outline.from_json(document.headings_json),
        deleted_at=document.deleted_at,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def _to_summary(document: Document, category_name: str | None) -> DocumentSummary:
    """组装列表摘要，章节数由大纲快照长度得出，不回传大纲数组。"""
    return DocumentSummary(
        id=document.id,
        category_id=document.category_id,
        category_name=category_name,
        title=document.title,
        excerpt=document.excerpt,
        word_count=document.word_count,
        section_count=len(outline.from_json(document.headings_json)),
        deleted_at=document.deleted_at,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def _apply_derived(document: Document, content: str) -> None:
    """正文变更后重算摘要与字数，与 content 保持同一次写入。"""
    document.excerpt = derive.summarize(content)
    document.word_count = derive.count_words(content)


def _snapshot(session: Session, document: Document) -> None:
    """在覆盖正文前写入历史副本，并裁掉超出保留数的旧副本。

    与最近一份内容相同则不重复记录，避免连续保存产生等价副本。
    """
    latest = session.execute(
        select(DocumentRevision.content)
        .where(DocumentRevision.document_id == document.id)
        .order_by(DocumentRevision.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if latest == document.content:
        return
    session.add(
        DocumentRevision(
            document_id=document.id,
            title=document.title,
            content=document.content,
            word_count=document.word_count,
        )
    )
    session.flush()
    cutoff = session.execute(
        select(DocumentRevision.id)
        .where(DocumentRevision.document_id == document.id)
        .order_by(DocumentRevision.id.desc())
        .offset(REVISION_KEEP)
        .limit(1)
    ).scalar_one_or_none()
    if cutoff is not None:
        session.execute(
            delete(DocumentRevision).where(
                DocumentRevision.document_id == document.id,
                DocumentRevision.id <= cutoff,
            )
        )


def _check_category(session: Session, category_id: int | None) -> None:
    """校验分类引用存在；空值表示未分类。"""
    if category_id is None:
        return
    if session.get(Category, category_id) is None:
        raise DomainError("分类不存在")


def list_documents(session: Session, query: DocumentFilterRequest) -> list[DocumentSummary]:
    """按回收站视图、分类维度与排序条件返回文档摘要并附带分类名。"""
    statement = select(Document, Category.name).outerjoin(Category, Document.category_id == Category.id)
    if query.deleted:
        statement = statement.where(Document.deleted_at.is_not(None))
    else:
        statement = statement.where(Document.deleted_at.is_(None))

    if query.only_uncategorized:
        statement = statement.where(Document.category_id.is_(None))
    elif query.category_id is not None:
        statement = statement.where(Document.category_id == query.category_id)

    column = {
        "updated_at": Document.updated_at,
        "created_at": Document.created_at,
        "title": Document.title,
    }[query.sort_by]
    order = column.asc() if query.sort_dir == "asc" else column.desc()
    # 同值时按标识兜底，保证翻页与重复请求的顺序稳定。
    rows = session.execute(statement.order_by(order, Document.id)).all()
    return [_to_summary(document, category_name) for document, category_name in rows]


def get_document(session: Session, document_id: int) -> Document:
    """按标识获取文档，不存在时抛出异常。"""
    document = session.get(Document, document_id)
    if document is None:
        raise NotFoundError("文档不存在")
    return document


def create_document(session: Session, payload: DocumentCreateRequest) -> Document:
    """新建文档并同步大纲；正文中的标题自动补写锚点标记。"""
    content, headings = outline.normalize(payload.content)
    document = Document(
        category_id=payload.category_id,
        title=payload.title,
        content=content,
        headings_json=outline.to_json(headings),
    )
    _apply_derived(document, content)
    with session.begin():
        _check_category(session, payload.category_id)
        session.add(document)
    return document


def update_document(session: Session, payload: DocumentUpdateRequest) -> Document:
    """更新文档内容或分类；内容变化时重新解析大纲。"""
    with session.begin():
        document = session.get(Document, payload.id)
        if document is None:
            raise NotFoundError("文档不存在")
        if "category_id" in payload.model_fields_set:
            _check_category(session, payload.category_id)
            document.category_id = payload.category_id
        if payload.content is not None:
            content, headings = outline.normalize(payload.content)
            if content != document.content:
                # 副本必须在覆盖之前、标题变更之前写入，才是完整的旧状态。
                _snapshot(session, document)
                document.content = content
                document.headings_json = outline.to_json(headings)
                _apply_derived(document, content)
        if payload.title is not None:
            document.title = payload.title
    return document


def delete_document(session: Session, document_id: int) -> None:
    """把文档移入回收站，保留内容以便恢复。"""
    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        if document.deleted_at is None:
            document.deleted_at = _utcnow()


def delete_documents(session: Session, ids: list[int]) -> None:
    """批量移入回收站，跳过不存在或已在回收站的标识。"""
    with session.begin():
        session.execute(
            update(Document)
            .where(Document.id.in_(ids), Document.deleted_at.is_(None))
            .values(deleted_at=_utcnow())
        )


def restore_document(session: Session, document_id: int) -> Document:
    """从回收站恢复文档；原分类已被删除时落为未分类。"""
    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        document.deleted_at = None
        if document.category_id is not None and session.get(Category, document.category_id) is None:
            document.category_id = None
    return document


def purge_document(session: Session, document_id: int) -> None:
    """彻底删除文档及其历史版本，不可恢复。"""
    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        session.execute(
            delete(DocumentRevision).where(DocumentRevision.document_id == document_id)
        )
        session.delete(document)


def list_revisions(session: Session, document_id: int) -> list[RevisionOut]:
    """返回文档的历史版本摘要，按时间倒序且不含正文。"""
    get_document(session, document_id)
    rows = session.execute(
        select(DocumentRevision)
        .where(DocumentRevision.document_id == document_id)
        .order_by(DocumentRevision.id.desc())
        .limit(REVISION_KEEP)
    ).scalars()
    return [
        RevisionOut(
            id=item.id,
            title=item.title,
            word_count=item.word_count,
            created_at=item.created_at,
        )
        for item in rows
    ]


def get_revision(session: Session, revision_id: int) -> RevisionDetailOut:
    """读取单个历史版本的正文，用于回填编辑器。"""
    revision = session.get(DocumentRevision, revision_id)
    if revision is None:
        raise NotFoundError("历史版本不存在")
    return RevisionDetailOut(
        id=revision.id,
        title=revision.title,
        word_count=revision.word_count,
        created_at=revision.created_at,
        content=revision.content,
    )


def import_document(session: Session, filename: str, content: bytes, category_id: int | None) -> Document:
    """导入单个 .md 文件，文件名或一级标题作为文档标题。"""
    if Path(filename).suffix.lower() != ".md":
        raise DomainError("仅支持 .md 文件")
    if len(content) > MAX_IMPORT_BYTES:
        raise DomainError("文件大小超过限制")
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DomainError("文件不是合法的 UTF-8 文本") from exc

    normalized, headings = outline.normalize(text)
    title = next((h.title for h in headings if h.level == 1), Path(filename).stem)
    return create_document(
        session,
        DocumentCreateRequest(category_id=category_id, title=title, content=normalized),
    )


def unassign_category(session: Session, category_id: int) -> None:
    """把指定分类下的文档转为未分类；回收站中的文档保留原分类，便于恢复。"""
    session.execute(
        update(Document)
        .where(Document.category_id == category_id, Document.deleted_at.is_(None))
        .values(category_id=None)
    )


def backfill_derived(session: Session) -> None:
    """为派生字段缺失的既有文档补齐摘要与字数，重复调用无副作用。"""
    with session.begin():
        rows = session.execute(
            select(Document).where(
                Document.word_count == 0, func.length(func.trim(Document.content)) > 0
            )
        ).scalars()
        for document in rows:
            _apply_derived(document, document.content)


def document_to_out(document: Document) -> DocumentOut:
    """公开转换入口，供路由组装响应。"""
    return _to_out(document)
