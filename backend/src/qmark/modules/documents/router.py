"""文档接口：列表与 CRUD、回收站、导入；全部 POST，导入走 multipart。"""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.documents import service
from qmark.modules.documents.schemas import (
    DocumentCreateRequest,
    DocumentFilterRequest,
    DocumentIdRequest,
    DocumentIdsRequest,
    DocumentUpdateRequest,
    RevisionIdRequest,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/list", summary="文档列表")
def list_documents(
    payload: DocumentFilterRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按分类、回收站视图与排序返回文档摘要，正文需另行读取详情。"""
    documents = service.list_documents(session, payload)
    return success([item.model_dump() for item in documents])


@router.post("/detail", summary="文档详情")
def get_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回文档原文与章节大纲。"""
    document = service.get_document(session, payload.id)
    return success(service.document_to_out(document).model_dump())


@router.post("/revisions", summary="历史版本列表")
def list_revisions(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回文档的历史版本摘要，不含正文。"""
    return success([item.model_dump() for item in service.list_revisions(session, payload.id)])


@router.post("/revision", summary="历史版本详情")
def get_revision(payload: RevisionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回单个历史版本的正文，供回填编辑器。"""
    return success(service.get_revision(session, payload.id).model_dump())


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
    """更新文档内容、标题或分类。"""
    return success(service.document_to_out(service.update_document(session, payload)).model_dump())


@router.post("/delete", summary="移入回收站")
def delete_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """把文档移入回收站，保留原文以便恢复。"""
    service.delete_document(session, payload.id)
    return success()


@router.post("/delete-batch", summary="批量移入回收站")
def delete_documents(
    payload: DocumentIdsRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """批量移入回收站，跳过已在回收站的标识。"""
    service.delete_documents(session, payload.ids)
    return success()


@router.post("/restore", summary="从回收站恢复")
def restore_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """恢复文档；原分类不存在时落为未分类。"""
    document = service.restore_document(session, payload.id)
    return success(service.document_to_out(document).model_dump())


@router.post("/purge", summary="彻底删除")
def purge_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """彻底删除文档，不可恢复。"""
    service.purge_document(session, payload.id)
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
