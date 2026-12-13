"""作品管理接口，继承书库的登录保护。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from . import work_schemas as schemas, work_service as service

router = APIRouter(prefix="/works")


@router.post("/list", summary="检索作品")
def list_work(payload: schemas.Filter, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.list_work(session, payload))


@router.post("/detail", summary="查看作品")
def detail_work(payload: schemas.Identity, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.detail_work(session, payload))


@router.post("/save", summary="保存作品")
def save_work(payload: schemas.Draft, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.save_work(session, payload))


@router.post("/import", summary="导入作品")
def import_work(payload: schemas.Import, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.import_work(session, payload))


@router.post("/batch", summary="批量处理作品")
def batch_work(payload: schemas.Batch, session: Session = Depends(get_db)) -> dict[str, object]:
    return success(service.batch_work(session, payload))
