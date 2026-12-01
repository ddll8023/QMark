"""分类接口：全部 POST，业务动作由路径区分。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.categories import service
from qmark.modules.categories.schemas import (
    CategoryCreateRequest,
    CategoryIdRequest,
    CategoryOut,
    CategoryUpdateRequest,
)

router = APIRouter(prefix="/categories", tags=["categories"])


@router.post("/list", summary="分类列表")
def list_categories(session: Session = Depends(get_db)) -> dict[str, object]:
    """返回全部分类。"""
    return success([CategoryOut.model_validate(item) for item in service.list_categories(session)])


@router.post("/create", summary="新建分类")
def create_category(
    payload: CategoryCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """新建分类。"""
    return success(CategoryOut.model_validate(service.create_category(session, payload)))


@router.post("/update", summary="更新分类")
def update_category(
    payload: CategoryUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新分类名称或排序。"""
    return success(CategoryOut.model_validate(service.update_category(session, payload)))


@router.post("/delete", summary="删除分类")
def delete_category(payload: CategoryIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """删除分类，其下文档移入暂存箱；系统分类不可删除。"""
    service.delete_category(session, payload.id)
    return success()
