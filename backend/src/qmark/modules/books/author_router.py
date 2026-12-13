"""作者管理接口，继承书库的登录保护。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from . import author_schemas as schemas, author_service as service

router = APIRouter(prefix="/authors")


@router.post("/list", summary="检索作者")
def list_author(payload: schemas.Search, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.list_author(session, payload))


@router.post("/detail", summary="查看作者")
def detail_author(payload: schemas.Identity, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.detail_author(session, payload))


@router.post("/save", summary="保存作者")
def save_author(payload: schemas.Profile, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.save_author(session, payload))


@router.post("/delete", summary="删除作者")
def delete_author(payload: schemas.Identity, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.delete_author(session, payload))
