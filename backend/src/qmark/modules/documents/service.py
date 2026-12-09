"""文档业务用例：CRUD、批量导入、目录树层级与同级重排、章节大纲同步与回收站；保存正文会刷新题目关联的小节标题快照，文档进出回收站会触发题目归档重算。"""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.core.logging import get_logger
from qmark.modules.categories.models import Category
from qmark.modules.categories.service import inbox_id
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

logger = get_logger(__name__)

MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_TITLE_LENGTH = 200
MAX_TREE_DEPTH = 32


def _utcnow() -> datetime:
    """写入无时区的 UTC 时间；会话时区已固定为 UTC，与库内默认值同源。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _to_out(document: Document) -> DocumentOut:
    """把 ORM 文档转换为详情响应模型，解析大纲快照。"""
    return DocumentOut(
        id=document.id,
        category_id=document.category_id,
        parent_id=document.parent_id,
        sort_order=document.sort_order,
        is_group=document.is_group,
        title=document.title,
        content=document.content,
        excerpt=document.excerpt,
        word_count=document.word_count,
        headings=outline.from_json(document.headings_json),
        deleted_at=document.deleted_at,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def _to_summary(document: Document, category_name: str | None, child_count: int) -> DocumentSummary:
    """组装列表摘要，章节数由大纲快照长度得出，不回传大纲数组。"""
    return DocumentSummary(
        id=document.id,
        category_id=document.category_id,
        category_name=category_name,
        parent_id=document.parent_id,
        sort_order=document.sort_order,
        child_count=child_count,
        is_group=document.is_group,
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


def _resolve_category(session: Session, category_id: int | None) -> int:
    """校验分类引用存在；空值归一到暂存箱，保证写入的分类标识非空。"""
    target = inbox_id(session) if category_id is None else category_id
    if session.get(Category, target) is None:
        raise DomainError("分类不存在")
    return target


def _validate_parent(
    session: Session,
    category_id: int,
    parent_id: int | None,
    exclude_id: int | None = None,
) -> int | None:
    """校验父文档存在于同分类且不构成环；空值表示根层。"""
    if parent_id is None:
        return None
    if parent_id == exclude_id:
        raise DomainError("文档不能成为自己的父级")
    parent = session.get(Document, parent_id)
    if parent is None or parent.deleted_at is not None:
        raise DomainError("父文档不存在")
    if parent.category_id != category_id:
        raise DomainError("父文档与本文档不在同一分类")
    current = parent
    for _ in range(MAX_TREE_DEPTH):
        if current.parent_id is None:
            return parent_id
        if current.parent_id == exclude_id:
            raise DomainError("文档不能移动到自己的子文档之下")
        ancestor = session.get(Document, current.parent_id)
        if ancestor is None:
            break
        current = ancestor
    raise DomainError("目录层级异常")


def list_documents(session: Session, query: DocumentFilterRequest) -> list[DocumentSummary]:
    """按回收站视图、分类维度与排序条件返回文档摘要并附带分类名与子节点数。"""
    statement = select(Document, Category.name).outerjoin(Category, Document.category_id == Category.id)
    if query.deleted:
        statement = statement.where(Document.deleted_at.is_not(None))
    else:
        statement = statement.where(Document.deleted_at.is_(None))

    if query.category_id is not None:
        statement = statement.where(Document.category_id == query.category_id)

    column = {
        "updated_at": Document.updated_at,
        "created_at": Document.created_at,
        "title": Document.title,
    }[query.sort_by]
    order = column.asc() if query.sort_dir == "asc" else column.desc()
    # 同值时按标识兜底，保证翻页与重复请求的顺序稳定。
    rows = session.execute(statement.order_by(order, Document.id)).all()
    counts = Counter(document.parent_id for document, _ in rows)
    return [_to_summary(document, category_name, counts.get(document.id, 0)) for document, category_name in rows]


def get_document(session: Session, document_id: int) -> Document:
    """按标识获取文档，不存在时抛出异常。"""
    document = session.get(Document, document_id)
    if document is None:
        raise NotFoundError("文档不存在")
    return document


def create_document(session: Session, payload: DocumentCreateRequest) -> Document:
    """新建文档并同步大纲；parent_id 指定同分类的父文档。

    分组（is_group）是导航容器：正文强制为空且不派生摘要与字数，
    避免出现「0 字的文档却有摘要」这类不一致状态。
    """
    with session.begin():
        category_id = _resolve_category(session, payload.category_id)
        parent_id = _validate_parent(session, category_id, payload.parent_id)
        if payload.is_group:
            content, headings = "", []
        else:
            content, headings = outline.normalize(payload.content)
        document = Document(
            category_id=category_id,
            parent_id=parent_id,
            sort_order=payload.sort_order,
            is_group=payload.is_group,
            title=payload.title,
            content=content,
            headings_json=outline.to_json(headings),
        )
        if not payload.is_group:
            _apply_derived(document, content)
        session.add(document)
    logger.info(
        "新建文档 id=%s 分类=%s 父级=%s 分组=%s",
        document.id,
        document.category_id,
        document.parent_id,
        document.is_group,
    )
    return document


def update_document(session: Session, payload: DocumentUpdateRequest) -> Document:
    """更新文档内容、标题或目录位置；切换分类时未显式指定父级则落到根层。"""
    with session.begin():
        document = session.get(Document, payload.id)
        if document is None:
            raise NotFoundError("文档不存在")
        if document.is_group and payload.content is not None:
            raise DomainError("分组不承载正文")
        fields = payload.model_fields_set
        category_id = document.category_id
        if "category_id" in fields:
            category_id = _resolve_category(session, payload.category_id)
            document.category_id = category_id
            if "parent_id" not in fields:
                document.parent_id = None
        if "parent_id" in fields:
            document.parent_id = _validate_parent(session, category_id, payload.parent_id, document.id)
        if "sort_order" in fields and payload.sort_order is not None:
            document.sort_order = payload.sort_order
        if payload.content is not None:
            content, headings = outline.normalize(payload.content)
            if content != document.content:
                document.content = content
                document.headings_json = outline.to_json(headings)
                _apply_derived(document, content)
                # 小标题改名后锚点不变、关联仍有效，但快照标题必须跟着走。
                from qmark.modules.questions.service import sync_link_titles

                sync_link_titles(session, document.id, headings)
        if payload.title is not None:
            document.title = payload.title
    # 只记字段名不记值：正文与标题属于用户内容，排查时用 id 回查即可。
    logger.info("更新文档 id=%s 字段=%s", document.id, ",".join(sorted(fields)) or "无")
    return document


def _promote_children(session: Session, document_id: int, target_parent_id: int | None) -> None:
    """把指定文档的直接子节点上提到其父级，避免删除后残留孤儿节点。"""
    session.execute(
        update(Document).where(Document.parent_id == document_id).values(parent_id=target_parent_id)
    )


def reorder_document(
    session: Session,
    document_id: int,
    parent_id: int | None,
    ordered_ids: list[int],
) -> None:
    """把文档挂到目标父级下，并按 ordered_ids 重写同级 sort_order。

    一次事务内完成「改父级 + 整段重排」，避免前端循环调用 update 时出现
    写了一半的中间态。ordered_ids 必须与目标父级当前的全部子项集合一致，
    否则说明目录已被其他操作改动，直接拒绝让前端刷新，而不是按残缺顺序落库。
    """
    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        category_id = document.category_id
        if category_id is None:
            raise DomainError("文档缺少知识库归属")
        target_parent = _validate_parent(session, category_id, parent_id, document.id)
        if document.parent_id != target_parent:
            document.parent_id = target_parent
            # 改父级后立即落库，下面的同级查询才能把本文档算进去。
            session.flush()
        condition = (
            Document.parent_id.is_(None) if target_parent is None else Document.parent_id == target_parent
        )
        siblings = session.scalars(
            select(Document).where(
                Document.category_id == category_id,
                Document.deleted_at.is_(None),
                condition,
            )
        ).all()
        expected = {item.id for item in siblings}
        if expected != set(ordered_ids) or len(ordered_ids) != len(expected):
            raise DomainError("目录已变化，请刷新后重试")
        by_id = {item.id: item for item in siblings}
        for index, item_id in enumerate(ordered_ids):
            by_id[item_id].sort_order = index
    logger.info("重排目录 id=%s 父级=%s 同级=%s", document_id, target_parent, len(ordered_ids))


def delete_document(session: Session, document_id: int) -> None:
    """把文档移入回收站，直接子节点上提，保留内容以便恢复；失去全部来源的题目转为归档。"""
    from qmark.modules.questions.service import refresh_archive_for_documents

    moved = False
    archived = 0
    revived = 0
    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        if document.deleted_at is None:
            _promote_children(session, document_id, document.parent_id)
            document.deleted_at = _utcnow()
            # 会话关闭了 autoflush，必须先落库，归档重算才能看到新的删除状态。
            session.flush()
            archived, revived = refresh_archive_for_documents(session, [document_id])
            moved = True
    # 成功日志放在提交之后：提交失败时不该留下「已删除」的审计痕迹。
    if moved:
        logger.info(
            "文档移入回收站 id=%s 归档=%s 解除归档=%s", document_id, archived, revived
        )


def delete_documents(session: Session, ids: list[int]) -> None:
    """批量移入回收站，逐个上提子节点；跳过不存在或已在回收站的标识，失去全部来源的题目转为归档。"""
    from qmark.modules.questions.service import refresh_archive_for_documents

    archived = 0
    revived = 0
    with session.begin():
        documents = session.scalars(select(Document).where(Document.id.in_(ids))).all()
        affected: list[int] = []
        for document in documents:
            if document.deleted_at is None:
                _promote_children(session, document.id, document.parent_id)
                document.deleted_at = _utcnow()
                affected.append(document.id)
        session.flush()
        archived, revived = refresh_archive_for_documents(session, affected)
    logger.info(
        "批量移入回收站 请求=%s 实际=%s 归档=%s 解除归档=%s",
        len(ids),
        len(affected),
        archived,
        revived,
    )


def restore_document(session: Session, document_id: int) -> Document:
    """从回收站恢复文档；分类或父级失效时改投暂存箱根层，相关题目同时解除归档。"""
    from qmark.modules.questions.service import refresh_archive_for_documents

    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        document.deleted_at = None
        relocated = False
        if document.category_id is None or session.get(Category, document.category_id) is None:
            document.category_id = inbox_id(session)
            document.parent_id = None
            relocated = True
        elif document.parent_id is not None:
            parent = session.get(Document, document.parent_id)
            if parent is None or parent.deleted_at is not None or parent.category_id != document.category_id:
                document.parent_id = None
                relocated = True
        session.flush()
        archived, revived = refresh_archive_for_documents(session, [document_id])
    logger.info(
        "恢复文档 id=%s 分类=%s 父级=%s 改投=%s 归档=%s 解除归档=%s",
        document.id,
        document.category_id,
        document.parent_id,
        relocated,
        archived,
        revived,
    )
    return document


def purge_document(session: Session, document_id: int) -> None:
    """彻底删除文档；直接子节点上提，关联题目解除绑定，失去全部来源的题目转为归档。"""
    from qmark.modules.questions.service import (
        detach_document,
        linked_question_ids,
        refresh_archive_for_questions,
    )

    with session.begin():
        document = session.get(Document, document_id)
        if document is None:
            raise NotFoundError("文档不存在")
        _promote_children(session, document_id, document.parent_id)
        # 先取受影响题目：解绑之后关联已不存在，再查就查不到了。
        affected = linked_question_ids(session, [document_id])
        links = detach_document(session, document_id)
        archived, revived = refresh_archive_for_questions(session, affected)
        session.delete(document)
    logger.info(
        "彻底删除文档 id=%s 解绑关联=%s 受影响题目=%s 归档=%s 解除归档=%s",
        document_id,
        links,
        len(affected),
        archived,
        revived,
    )


def _import_title(filename: str, headings: list[outline.Heading]) -> str:
    """标题优先取文件名，其次一级标题，最后占位名；统一裁剪到字段上限。

    文件名才是笔记的真实标题，正文首个一级标题常是章节名；文件名缺失时才回退到一级标题。
    """
    title = Path(filename).stem.strip()
    if not title:
        title = next((item.title for item in headings if item.level == 1), "").strip()
    return (title or "未命名文档")[:MAX_TITLE_LENGTH]


def _title_exists(session: Session, category_id: int, title: str) -> bool:
    """同分类下是否已有未删除的同名文档。"""
    return (
        session.execute(
            select(Document.id)
            .where(
                Document.category_id == category_id,
                Document.title == title,
                Document.deleted_at.is_(None),
            )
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
    category_id: int,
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
    """批量导入 .md 文件；空分类归一到暂存箱，导入文档落根目录，单篇失败不影响其余。"""
    with session.begin():
        target = _resolve_category(session, category_id)
    imported: list[ImportItem] = []
    skipped: list[ImportIssue] = []
    failed: list[ImportIssue] = []
    for filename, content in files:
        try:
            document = _import_one(session, filename, content, target, skip_existing)
        except DomainError as exc:
            failed.append(ImportIssue(name=filename, reason=exc.public_message))
            logger.warning("导入失败 文件=%s 原因=%s", filename, exc.public_message)
            continue
        if document is None:
            skipped.append(ImportIssue(name=filename, reason="同分类下已存在同名文档"))
            continue
        imported.append(ImportItem(id=document.id, title=document.title))
    logger.info(
        "批量导入完成 分类=%s 成功=%s 跳过=%s 失败=%s",
        target,
        len(imported),
        len(skipped),
        len(failed),
    )
    return ImportOut(imported=imported, skipped=skipped, failed=failed)


def move_to_inbox(session: Session, category_id: int) -> int:
    """删除分类时把其下全部文档（含回收站）移入暂存箱根层，返回迁移条数。"""
    result = session.execute(
        update(Document)
        .where(Document.category_id == category_id)
        .values(category_id=inbox_id(session), parent_id=None)
    )
    return max(result.rowcount or 0, 0)


def backfill_inbox(session: Session) -> None:
    """为既有空分类文档补上暂存箱归属；重复调用无副作用。"""
    with session.begin():
        target = inbox_id(session)
        result = session.execute(
            update(Document)
            .where(Document.category_id.is_(None))
            .values(category_id=target, parent_id=None)
        )
        moved = max(result.rowcount or 0, 0)
    if moved:
        logger.info("暂存箱回填完成 文档=%s", moved)


def backfill_derived(session: Session) -> None:
    """为派生字段缺失的既有文档补齐摘要与字数，重复调用无副作用。"""
    with session.begin():
        rows = session.execute(
            select(Document).where(
                Document.word_count == 0, func.length(func.trim(Document.content)) > 0
            )
        ).scalars()
        repaired = 0
        for document in rows:
            _apply_derived(document, document.content)
            repaired += 1
    if repaired:
        logger.info("派生字段回填完成 文档=%s", repaired)


def document_to_out(document: Document) -> DocumentOut:
    """公开转换入口，供路由组装响应。"""
    return _to_out(document)
