"""分类业务用例：CRUD 与系统暂存箱；删分类时其下文档移入暂存箱。"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from qmark.core.exceptions import ConflictError, DomainError, NotFoundError
from qmark.modules.categories.models import Category
from qmark.modules.categories.schemas import CategoryCreateRequest, CategoryUpdateRequest

INBOX_NAME = "暂存箱"


def list_categories(session: Session) -> list[Category]:
    """按排序权重与标识返回全部分类，含系统暂存箱。"""
    return list(session.scalars(select(Category).order_by(Category.sort_order, Category.id)).all())


def ensure_inbox(session: Session) -> Category:
    """幂等创建系统暂存箱；既有同名分类就地升级，避免名称冲突。"""
    with session.begin():
        category = session.scalar(select(Category).where(Category.is_system.is_(True)))
        if category is not None:
            return category
        category = session.scalar(select(Category).where(Category.name == INBOX_NAME))
        if category is not None:
            category.is_system = True
            category.sort_order = -1
            return category
        category = Category(name=INBOX_NAME, sort_order=-1, is_system=True)
        session.add(category)
        session.flush()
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
    """删除分类；系统分类不可删，其下文档由文档服务移入暂存箱。"""
    from qmark.modules.documents.service import move_to_inbox

    with session.begin():
        category = session.get(Category, category_id)
        if category is None:
            raise NotFoundError("分类不存在")
        if category.is_system:
            raise DomainError("系统分类不可删除")
        move_to_inbox(session, category_id)
        session.delete(category)
