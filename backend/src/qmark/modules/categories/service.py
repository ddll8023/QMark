"""分类业务用例：CRUD，删除时将文档转为未分类。"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from qmark.core.exceptions import ConflictError, NotFoundError
from qmark.modules.categories.models import Category
from qmark.modules.categories.schemas import CategoryCreateRequest, CategoryUpdateRequest


def list_categories(session: Session) -> list[Category]:
    """按排序权重与标识返回全部分类。"""
    return list(session.scalars(select(Category).order_by(Category.sort_order, Category.id)).all())


def create_category(session: Session, payload: CategoryCreateRequest) -> Category:
    """新建分类，名称重复时抛出冲突。"""
    category = Category(name=payload.name, sort_order=payload.sort_order)
    with session.begin():
        session.add(category)
        try:
            session.flush()
        except IntegrityError as exc:
            raise ConflictError("分类名称已存在") from exc
    return category


def update_category(session: Session, payload: CategoryUpdateRequest) -> Category:
    """更新分类名称或排序，未提供的字段保持不变。"""
    with session.begin():
        category = session.get(Category, payload.id)
        if category is None:
            raise NotFoundError("分类不存在")
        if payload.name is not None:
            category.name = payload.name
        if payload.sort_order is not None:
            category.sort_order = payload.sort_order
        try:
            session.flush()
        except IntegrityError as exc:
            raise ConflictError("分类名称已存在") from exc
    return category


def delete_category(session: Session, category_id: int) -> None:
    """删除分类；其下文档由文档服务转为未分类。"""
    from qmark.modules.documents.service import unassign_category

    with session.begin():
        category = session.get(Category, category_id)
        if category is None:
            raise NotFoundError("分类不存在")
        unassign_category(session, category_id)
        session.delete(category)
