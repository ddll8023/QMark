"""文档业务用例：CRUD、导入与章节大纲同步。"""

from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.documents import outline
from qmark.modules.documents.models import Document
from qmark.modules.documents.schemas import DocumentCreateRequest, DocumentOut, DocumentUpdateRequest

MAX_IMPORT_BYTES = 2 * 1024 * 1024


def _to_out(document: Document) -> DocumentOut:
    """把 ORM 文档转换为响应模型，解析大纲快照。"""
    return DocumentOut(
        id=document.id,
        category_id=document.category_id,
        title=document.title,
        content=document.content,
        headings=outline.from_json(document.headings_json),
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


def list_documents(session: Session, category_id: int | None = None) -> list[Document]:
    """按分类筛选文档，未指定时返回全部。"""
    statement = select(Document)
    if category_id is not None:
        statement = statement.where(Document.category_id == category_id)
    return list(session.scalars(statement.order_by(Document.updated_at.desc(), Document.id)).all())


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
    """删除文档并清理其关联记录，题目本体保留。"""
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
    """把指定分类下的文档转为未分类；由调用方事务持有，不自行提交。"""
    session.execute(
        update(Document).where(Document.category_id == category_id).values(category_id=None)
    )


def document_to_out(document: Document) -> DocumentOut:
    """公开转换入口，供关联服务组装题目详情。"""
    return _to_out(document)
