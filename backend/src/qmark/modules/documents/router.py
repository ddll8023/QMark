"""文档接口：全部 POST，导入走 multipart，其余走 JSON 请求模型。"""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.documents import service
from qmark.modules.documents.schemas import (
    DocumentCreateRequest,
    DocumentFilterRequest,
    DocumentIdRequest,
    DocumentUpdateRequest,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/list", summary="文档列表")
def list_documents(
    payload: DocumentFilterRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按分类筛选文档。"""
    documents = service.list_documents(session, payload.category_id)
    return success([service.document_to_out(item).model_dump() for item in documents])


@router.post("/detail", summary="文档详情")
def get_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回文档原文与章节大纲。"""
    return success(service.document_to_out(service.get_document(session, payload.id)).model_dump())


@router.post("/create", summary="新建文档")
def create_document(
    payload: DocumentCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """新建文档并同步大纲。"""
    return success(service.document_to_out(service.create_document(session, payload)).model_dump())


@router.post("/update", summary="更新文档")
def update_document(
    payload: DocumentUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新文档内容或分类。"""
    return success(service.document_to_out(service.update_document(session, payload)).model_dump())


@router.post("/delete", summary="删除文档")
def delete_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """删除文档并清理关联。"""
    service.delete_document(session, payload.id)
    return success()


@router.post("/import", summary="导入 Markdown 文件")
def import_document(
    file: UploadFile = File(...),
    category_id: int | None = Form(default=None),
    session: Session = Depends(get_db),
) -> dict[str, object]:
    """导入单个 .md 文件。"""
    content = file.file.read()
    document = service.import_document(session, file.filename or "", content, category_id)
    return success(service.document_to_out(document).model_dump())
