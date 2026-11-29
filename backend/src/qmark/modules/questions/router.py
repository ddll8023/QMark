"""题库接口：全部 POST，JSON 录入与直接录入并列。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.questions import service
from qmark.modules.questions.schemas import (
    QuestionCreateRequest,
    QuestionIdRequest,
    QuestionImportJsonRequest,
    QuestionQueryRequest,
    QuestionUpdateRequest,
)

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("/list", summary="题目列表")
def list_questions(
    payload: QuestionQueryRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按条件筛选题目。"""
    questions = service.list_questions(session, payload)
    return success([service.question_to_out(session, item).model_dump() for item in questions])


@router.post("/detail", summary="题目详情")
def get_question(payload: QuestionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回单题详情及其关联列表。"""
    return success(
        service.question_to_out(session, service.get_question(session, payload.id)).model_dump()
    )


@router.post("/create", summary="直接录入新题")
def create_question(
    payload: QuestionCreateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """直接录入题目并建立关联。"""
    return success(
        service.question_to_out(session, service.create_question(session, payload)).model_dump()
    )


@router.post("/import-json", summary="JSON 单题录入")
def import_question_json(
    payload: QuestionImportJsonRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按 JSON 文本录入单题并建立关联。"""
    question = service.import_question_from_json(session, payload)
    return success(service.question_to_out(session, question).model_dump())


@router.post("/update", summary="编辑题目")
def update_question(
    payload: QuestionUpdateRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """编辑题目本体字段。"""
    return success(
        service.question_to_out(session, service.update_question(session, payload)).model_dump()
    )


@router.post("/delete", summary="删除题目")
def delete_question(payload: QuestionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """删除题目及其关联记录。"""
    service.delete_question(session, payload.id)
    return success()
