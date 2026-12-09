"""分类业务用例：CRUD、系统暂存箱与列表页聚合；删分类时其下文档移入暂存箱。"""

from datetime import datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from qmark.core.exceptions import ConflictError, DomainError, NotFoundError
from qmark.core.logging import get_logger
from qmark.modules.categories.models import Category
from qmark.modules.categories.schemas import CategoryCreateRequest, CategoryUpdateRequest

logger = get_logger(__name__)

INBOX_NAME = "暂存箱"


def list_category_stats(session: Session) -> list[tuple[Category, int, datetime | None]]:
    """返回分类及其文档数与最近更新时间，供知识库列表页一次取全。

    只统计未删除的真实文档：分组是导航容器，计入会让卡片数字虚高；
    最近更新时间同样只看文档，重命名分组不该把知识库顶到「最近更新」。
    """
    from qmark.modules.documents.models import Document

    is_doc = and_(Document.id.is_not(None), Document.is_group.is_(False))
    doc_count = func.coalesce(func.sum(case((is_doc, 1), else_=0)), 0)
    last_updated = func.max(case((is_doc, Document.updated_at), else_=None))
    rows = session.execute(
        select(Category, doc_count, last_updated)
        .outerjoin(Document, and_(Document.category_id == Category.id, Document.deleted_at.is_(None)))
        .group_by(Category.id)
        .order_by(Category.sort_order, Category.id)
    ).all()
    return [(category, int(count or 0), last) for category, count, last in rows]


def ensure_inbox(session: Session) -> Category:
    """幂等创建系统暂存箱；既有同名分类就地升级，避免名称冲突。"""
    created_id: int | None = None
    upgraded_id: int | None = None
    with session.begin():
        category = session.scalar(select(Category).where(Category.is_system.is_(True)))
        if category is not None:
            return category
        category = session.scalar(select(Category).where(Category.name == INBOX_NAME))
        if category is not None:
            category.is_system = True
            category.sort_order = -1
            upgraded_id = category.id
        else:
            category = Category(name=INBOX_NAME, sort_order=-1, is_system=True)
            session.add(category)
            session.flush()
            created_id = category.id
    # 提交后才记录：创建或升级失败时不留「已完成」的成功日志。
    if created_id is not None:
        logger.info("创建系统暂存箱 id=%s", created_id)
    elif upgraded_id is not None:
        logger.info("既有分类升级为暂存箱 id=%s", upgraded_id)
    return category


def inbox_id(session: Session) -> int:
    """返回系统暂存箱标识；调用方须先调用 ensure_inbox，且在事务内使用。"""
    category = session.scalar(select(Category).where(Category.is_system.is_(True)))
    if category is None:
        raise DomainError("系统暂存箱不存在")
    return category.id


def create_category(session: Session, payload: CategoryCreateRequest) -> Category:
    """新建分类，名称重复或占用系统名称时抛出冲突。"""
    if payload.name == INBOX_NAME:
        raise ConflictError("分类名称已存在")
    category = Category(name=payload.name, sort_order=payload.sort_order)
    with session.begin():
        session.add(category)
        try:
            session.flush()
        except IntegrityError as exc:
            raise ConflictError("分类名称已存在") from exc
    return category


def update_category(session: Session, payload: CategoryUpdateRequest) -> Category:
    """更新分类名称或排序；系统分类不可重命名，未提供的字段保持不变。"""
    with session.begin():
        category = session.get(Category, payload.id)
        if category is None:
            raise NotFoundError("分类不存在")
        if payload.name is not None:
            if category.is_system and payload.name != category.name:
                raise DomainError("系统分类不可重命名")
            if payload.name == INBOX_NAME and payload.name != category.name:
                raise ConflictError("分类名称已存在")
            category.name = payload.name
        if payload.sort_order is not None:
            category.sort_order = payload.sort_order
        try:
            session.flush()
        except IntegrityError as exc:
            raise ConflictError("分类名称已存在") from exc
    return category


def delete_category(session: Session, category_id: int) -> None:
    """删除分类；系统分类不可删，其下文档与题目由各自服务迁入暂存箱。"""
    from qmark.modules.documents.service import move_to_inbox
    from qmark.modules.questions.service import move_questions_to_inbox

    with session.begin():
        category = session.get(Category, category_id)
        if category is None:
            raise NotFoundError("分类不存在")
        if category.is_system:
            raise DomainError("系统分类不可删除")
        moved_documents = move_to_inbox(session, category_id)
        moved_questions = move_questions_to_inbox(session, category_id)
        session.delete(category)
    logger.info(
        "删除分类 id=%s 迁移文档=%s 迁移题目=%s",
        category_id,
        moved_documents,
        moved_questions,
    )
