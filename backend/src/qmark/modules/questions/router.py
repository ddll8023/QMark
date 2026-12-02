"""题库接口：列表、详情、增删改与 JSON 录题；全部 POST，与既有模块一致。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.questions import service
from qmark.modules.questions.schemas import (
    ImportJsonRequest,
    QuestionCreateRequest,
    QuestionFilterRequest,
    QuestionIdRequest,
    QuestionUpdateRequest,
)

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("/list", summary="题目列表")
def list_questions(
    payload: QuestionFilterRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按知识库、文档、小标题与题型筛选；响应不含答案与解析。"""
    questions = service.list_questions(session, payload)
    return success([item.model_dump() for item in questions])


@router.post("/detail", summary="题目详情")
def get_question(payload: QuestionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回题干、选项、答案、解析与关联列表。"""
    question = service.get_question(session, payload.id)
    return success(service.question_to_out(session, question).model_dump())


@router.post("/create", summary="新建题目")
def create_question(
    payload: QuestionCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """题目与关联一次提交，避免出现无关联的半成品。"""
    question = service.create_question(session, payload)
    return success(service.question_to_out(session, question).model_dump())


@router.post("/update", summary="更新题目")
def update_question(
    payload: QuestionUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """更新题目字段；links 传空数组即解绑全部关联。"""
    question = service.update_question(session, payload)
    return success(service.question_to_out(session, question).model_dump())


@router.post("/delete", summary="删除题目")
def delete_question(payload: QuestionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """物理删除题目及其关联，不可恢复。"""
    service.delete_question(session, payload.id)
    return success()


@router.post("/import-json", summary="JSON 录题")
def import_json(payload: ImportJsonRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """粘贴单题 JSON 入库，校验规则与表单提交完全一致。"""
    question = service.import_json(session, payload)
    return success(service.question_to_out(session, question).model_dump())
