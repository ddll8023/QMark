"""文档业务用例：CRUD、导入、章节大纲同步与回收站。"""

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.documents import outline
from qmark.modules.documents.models import Document
from qmark.modules.documents.schemas import (
    DocumentCreateRequest,
    DocumentFilterRequest,
    DocumentOut,
    DocumentUpdateRequest,
)

MAX_IMPORT_BYTES = 2 * 1024 * 1024


def _utcnow() -> datetime:
    """与 SQLite CURRENT_TIMESTAMP 保持一致：写入无时区的 UTC 时间。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _to_out(document: Document, question_count: int = 0) -> DocumentOut:
    """把 ORM 文档转换为响应模型，解析大纲快照。"""
    return DocumentOut(
        id=document.id,
        category_id=document.category_id,
        title=document.title,
        content=document.content,
        headings=outline.from_json(document.headings_json),
        deleted_at=document.deleted_at,
        question_count=question_count,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def _check_category(session: Session, category_id: int | None) -> None:
    """校验分类引用存在；空值表示未分类。"""
    if category_id is None:
        return
    from qmark.modules.categories.models import Category

    if session.get(Category, category_id) is None:
        raise DomainError("分类不存在")


def list_documents(session: Session, query: DocumentFilterRequest) -> list[Document]:
    """按回收站视图、分类维度与排序条件返回文档。"""
    statement = select(Document)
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
    return list(session.scalars(statement.order_by(order, Document.id).all()))


def question_counts(session: Session, document_ids: list[int]) -> dict[int, int]:
    """统计每篇文档关联的题目数量，供管理列表展示。"""
    if not document_ids:
        return {}
    from qmark.modules.links.models import QuestionDocumentLink

    statement = (
        select(QuestionDocumentLink.document_id, func.count(QuestionDocumentLink.question_id))
        .where(QuestionDocumentLink.document_id.in_(document_ids))
        .group_by(QuestionDocumentLink.document_id)
    )
    return {row[0]: row[1] for row in session.execute(statement).all()}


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
        if payload.title is not None:
            document.title = payload.title
        if payload.content is not None:
            content, headings = outline.normalize(payload.content)
            document.content = content
            document.headings_json = outline.to_json(headings)
    return document


def delete_document(session: Session, document_id: int) -> None:
    """把文档移入回收站；关联记录保留，恢复后章节定位仍有效。"""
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
    from qmark.modules.categories.models import Category

    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        document.deleted_at = None
        if document.category_id is not None and session.get(Category, document.category_id) is None:
            document.category_id = None
    return document


def purge_document(session: Session, document_id: int) -> None:
    """彻底删除文档并清理其关联记录，题目本体保留。"""
    from qmark.modules.links.service import delete_by_document

    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        delete_by_document(session, document_id)
        session.delete(document)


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


def document_to_out(document: Document, question_count: int = 0) -> DocumentOut:
    """公开转换入口，供关联服务组装题目详情。"""
    return _to_out(document, question_count)
