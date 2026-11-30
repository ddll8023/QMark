"""文档业务用例：CRUD、批量导入、章节大纲同步与回收站。"""

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.categories.models import Category
from qmark.modules.documents import derive, outline
from qmark.modules.documents.models import Document
from qmark.modules.documents.schemas import (
    DocumentCreateRequest,
    DocumentFilterRequest,
    DocumentOut,
    DocumentSummary,
    DocumentUpdateRequest,
    ImportIssue,
    ImportItem,
    ImportOut,
)

MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_TITLE_LENGTH = 200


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
        session.delete(document)


def _import_title(filename: str, headings: list[outline.Heading]) -> str:
    """标题优先取一级标题，其次文件名，最后占位名；统一裁剪到字段上限。"""
    title = next((item.title for item in headings if item.level == 1), "").strip()
    return (title or Path(filename).stem.strip() or "未命名文档")[:MAX_TITLE_LENGTH]


def _title_exists(session: Session, category_id: int | None, title: str) -> bool:
    """同分类下是否已有未删除的同名文档；未分类按 category_id 为空判定。"""
    scope = Document.category_id.is_(None) if category_id is None else Document.category_id == category_id
    return (
        session.execute(
            select(Document.id)
            .where(scope, Document.title == title, Document.deleted_at.is_(None))
            .limit(1)
        ).scalar_one_or_none()
        is not None
    )


def _strip_leading_heading(normalized: str, headings: list[outline.Heading], title: str) -> str:
    """正文首个一级标题与文档标题重复时删去该行及其锚点，标题只由字段承载。

    以锚点行定位真实标题行，避免误删代码块内的 `#` 开头内容。
    """
    first = headings[0] if headings else None
    if first is None or first.level != 1 or first.title != title:
        return normalized
    lines = normalized.splitlines()
    marker = outline.ANCHOR_LINE.format(anchor=first.anchor)
    for index in range(len(lines) - 1):
        if lines[index + 1] == marker and outline.HEADING_RE.match(lines[index]):
            del lines[index : index + 2]
            break
    return "\n".join(lines)


def _import_one(
    session: Session,
    filename: str,
    content: bytes,
    category_id: int | None,
    skip_existing: bool,
) -> Document | None:
    """导入单个 .md 文件；要求跳过且同分类已有同名文档时返回 None。"""
    if Path(filename).suffix.lower() != ".md":
        raise DomainError("仅支持 .md 文件")
    if len(content) > MAX_IMPORT_BYTES:
        raise DomainError("文件大小超过限制")
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DomainError("文件不是合法的 UTF-8 文本") from exc

    normalized, headings = outline.normalize(text)
    title = _import_title(filename, headings)
    body = _strip_leading_heading(normalized, headings, title)
    if skip_existing:
        # 查重单独提交事务：裸 select 会开启隐式事务，与 create_document 的 begin() 冲突。
        with session.begin():
            exists = _title_exists(session, category_id, title)
        if exists:
            return None
    return create_document(
        session,
        DocumentCreateRequest(category_id=category_id, title=title, content=body),
    )


def import_documents(
    session: Session,
    files: list[tuple[str, bytes]],
    category_id: int | None,
    skip_existing: bool,
) -> ImportOut:
    """批量导入 .md 文件；单篇校验失败只记入结果，已写入的文档不受影响。"""
    imported: list[ImportItem] = []
    skipped: list[ImportIssue] = []
    failed: list[ImportIssue] = []
    for filename, content in files:
        try:
            document = _import_one(session, filename, content, category_id, skip_existing)
        except DomainError as exc:
            failed.append(ImportIssue(name=filename, reason=exc.public_message))
            continue
        if document is None:
            skipped.append(ImportIssue(name=filename, reason="同分类下已存在同名文档"))
            continue
        imported.append(ImportItem(id=document.id, title=document.title))
    return ImportOut(imported=imported, skipped=skipped, failed=failed)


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
