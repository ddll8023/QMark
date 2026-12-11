"""题库接口：列表（分页）、详情、增删改、重要性调整、按筛选范围出题与归档批量清理；全部 POST，与既有模块一致。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from qmark.api.dependencies import get_db
from qmark.core.exceptions import success
from qmark.modules.questions import service
from qmark.modules.questions.schemas import (
    QuestionCreateRequest,
    QuestionFilterRequest,
    QuestionIdRequest,
    QuestionImportanceRequest,
    QuestionPage,
    QuestionUpdateRequest,
    QuizPage,
    QuizRequest,
)

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("/list", summary="题目列表")
def list_questions(
    payload: QuestionFilterRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按知识库、文档、小标题与题型筛选并分页；响应不含答案与解析，`total` 为命中总数。"""
    items, total = service.list_questions(session, payload)
    page = QuestionPage(items=items, total=total, page=payload.page, page_size=payload.page_size)
    return success(page.model_dump())


@router.post("/detail", summary="题目详情")
def get_question(payload: QuestionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """返回题干、选项、答案、解析与关联列表。"""
    question = service.get_question(session, payload.id)
    return success(service.question_to_out(session, question).model_dump())


@router.post("/quiz", summary="按筛选范围出题")
def build_quiz(payload: QuizRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """按知识库、文档、小标题、题型与关键词抽一轮题；含答案与解析，供前端判分。

    `total` 是命中可抽总数，`requested` 是请求题量，不足时由前端提示实际题量。
    """
    items, total = service.build_quiz(session, payload)
    page = QuizPage(items=items, total=total, requested=payload.count)
    return success(page.model_dump())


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


@router.post("/importance", summary="调整题目重要性")
def bump_importance(
    payload: QuestionImportanceRequest, session: Session = Depends(get_db)
) -> dict[str, object]:
    """按 ±1 增量调整重要性；不夹取范围，返回调整后的题目详情。"""
    question = service.bump_importance(session, payload.id, payload.delta)
    return success(service.question_to_out(session, question).model_dump())


@router.post("/delete", summary="删除题目")
def delete_question(payload: QuestionIdRequest, session: Session = Depends(get_db)) -> dict[str, object]:
    """物理删除题目及其关联，不可恢复。"""
    service.delete_question(session, payload.id)
    return success()


@router.post("/purge-archived", summary="清空归档待删除题目")
def purge_archived(session: Session = Depends(get_db)) -> dict[str, object]:
    """一次删除全部归档题及其关联；列表分页后前端拿不到全量，批量清理必须由服务端完成。"""
    removed = service.purge_archived(session)
    return success({"removed": removed})
