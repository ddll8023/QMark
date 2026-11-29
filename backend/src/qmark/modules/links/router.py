"""关联接口：全部 POST，提供设置、查询与删除。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.links import service
from qmark.modules.links.schemas import LinkIdRequest, LinkListRequest, LinkQueryRequest

router = APIRouter(prefix="/links", tags=["links"])


@router.post("/list", summary="关联列表")
def list_links(payload: LinkQueryRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """按题目、文档或章节筛选关联。"""
    links = service.list_links(session, payload)
    return success([service.to_out(link).model_dump(mode="json") for link in links])


@router.post("/set", summary="设置题目关联")
def set_links(
    payload: LinkListRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """全量替换指定题目的关联集合。"""
    links = service.set_links(session, payload.question_id, payload.links)
    return success([service.to_out(link).model_dump(mode="json") for link in links])


@router.post("/delete", summary="删除单条关联")
def delete_link(payload: LinkIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """按标识删除关联记录。"""
    service.delete_link(session, payload.id)
    return success()
