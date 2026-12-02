"""文档接口：列表与 CRUD、拖拽排序、回收站、批量导入；全部 POST，导入走 multipart 多文件。"""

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
    DocumentReorderRequest,
    DocumentUpdateRequest,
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


@router.post("/create", summary="新建文档")
def create_document(
    payload: DocumentCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """新建文档并同步大纲；parent_id 指定同分类的父文档。"""
    return success(service.document_to_out(service.create_document(session, payload)).model_dump())


@router.post("/update", summary="更新文档")
def update_document(
    payload: DocumentUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新文档内容、标题、分类或目录位置（parent_id 与 sort_order）。"""
    return success(service.document_to_out(service.update_document(session, payload)).model_dump())


@router.post("/reorder", summary="拖拽排序")
def reorder_document(
    payload: DocumentReorderRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """把文档挂到目标父级并按给定顺序重写同级 sort_order；目录已变化时拒绝。"""
    service.reorder_document(session, payload.id, payload.parent_id, payload.ordered_ids)
    return success()


@router.post("/delete", summary="移入回收站")
def delete_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """把文档移入回收站，直接子节点上提，保留原文以便恢复。"""
    service.delete_document(session, payload.id)
    return success()


@router.post("/delete-batch", summary="批量移入回收站")
def delete_documents(
    payload: DocumentIdsRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """批量移入回收站，逐个上提子节点；跳过已在回收站的标识。"""
    service.delete_documents(session, payload.ids)
    return success()


@router.post("/restore", summary="从回收站恢复")
def restore_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """恢复文档；原分类不存在或为空时移入暂存箱。"""
    document = service.restore_document(session, payload.id)
    return success(service.document_to_out(document).model_dump())


@router.post("/purge", summary="彻底删除")
def purge_document(payload: DocumentIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """彻底删除文档，不可恢复。"""
    service.purge_document(session, payload.id)
    return success()


@router.post("/import", summary="批量导入 Markdown 文件")
def import_documents(
    files: list[UploadFile] = File(...),
    category_id: int | None = Form(default=None),
    skip_existing: bool = Form(default=True),
    session: Session = Depends(get_db),
) -> dict[str, object]:
    """导入一批 .md 文件，返回成功、同名跳过与失败三组结果。"""
    payload = [(file.filename or "", file.file.read()) for file in files]
    result = service.import_documents(session, payload, category_id, skip_existing)
    return success(result.model_dump())
