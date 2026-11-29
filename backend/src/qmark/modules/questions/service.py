"""题库业务用例：CRUD、JSON 单题录入与双向查询。"""

import json

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.links.service import list_links, set_links_in_session, to_out as link_to_out
from qmark.modules.questions.enums import QuestionType
from qmark.modules.questions.models import Question
from qmark.modules.questions.schemas import (
    QuestionCreateRequest,
    QuestionFields,
    QuestionImportJsonRequest,
    QuestionOut,
    QuestionQueryRequest,
    QuestionUpdateRequest,
)


def _parse_json(payload: str) -> QuestionFields:
    """解析 JSON 文本并给出具体语法错误提示。"""
    try:
        raw = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise DomainError(f"JSON 语法错误：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}") from exc
    try:
        return QuestionFields.model_validate(raw)
    except PydanticValidationError as exc:
        detail = exc.errors()[0]
        location = ".".join(str(part) for part in detail.get("loc", ()))
        raise DomainError(f"题目字段校验失败：{location} {detail.get('msg', '')}") from exc


def _to_out(session: Session, question: Question) -> QuestionOut:
    """把 ORM 题目转换为响应模型，附带关联列表。"""
    from qmark.modules.links.schemas import LinkQueryRequest

    links = list_links(session, LinkQueryRequest(question_id=question.id))
    return QuestionOut(
        id=question.id,
        type=QuestionType(question.type),
        stem=question.stem,
        options=json.loads(question.options_json) if question.options_json else None,
        answer=question.answer,
        analysis=question.analysis,
        links=[link_to_out(link) for link in links],
        created_at=question.created_at,
        updated_at=question.updated_at,
    )


def _persist(session: Session, fields: QuestionFields) -> Question:
    """写入题目本体，不持有事务。"""
    question = Question(
        type=fields.type.value,
        stem=fields.stem,
        options_json=json.dumps([option.model_dump() for option in fields.options], ensure_ascii=False)
        if fields.options
        else None,
        answer=fields.answer,
        analysis=fields.analysis,
    )
    session.add(question)
    session.flush()
    return question


def create_question(session: Session, payload: QuestionCreateRequest) -> Question:
    """直接录入新题，并按请求建立关联。"""
    with session.begin():
        question = _persist(session, payload)
        set_links_in_session(session, question.id, payload.links)
        session.flush()
    return question


def import_question_from_json(session: Session, payload: QuestionImportJsonRequest) -> Question:
    """解析单题 JSON 后入库并建立关联。"""
    fields = _parse_json(payload.payload)
    with session.begin():
        question = _persist(session, fields)
        set_links_in_session(session, question.id, payload.links)
        session.flush()
    return question


def update_question(session: Session, payload: QuestionUpdateRequest) -> Question:
    """编辑题目本体字段，不改动关联；关联调整走 links 服务。"""
    with session.begin():
        question = session.get(Question, payload.id)
        if question is None:
            raise NotFoundError("题目不存在")
        question.type = payload.type.value
        question.stem = payload.stem
        question.options_json = (
            json.dumps([option.model_dump() for option in payload.options], ensure_ascii=False)
            if payload.options
            else None
        )
        question.answer = payload.answer
        question.analysis = payload.analysis
    return question


def delete_question(session: Session, question_id: int) -> None:
    """删除题目及其全部关联。"""
    from qmark.modules.links.service import delete_by_question

    with session.begin():
        question = session.get(Question, question_id)
        if question is None:
            raise NotFoundError("题目不存在")
        delete_by_question(session, question_id)
        session.delete(question)


def get_question(session: Session, question_id: int) -> Question:
    """按标识获取题目。"""
    question = session.get(Question, question_id)
    if question is None:
        raise NotFoundError("题目不存在")
    return question


def list_questions(session: Session, query: QuestionQueryRequest) -> list[Question]:
    """按题型、文档、章节或分类筛选题目；回收站中的文档不再贡献命中。"""
    statement = select(Question)
    if query.type is not None:
        statement = statement.where(Question.type == query.type.value)
    if query.document_id is not None or query.section_anchor is not None or query.category_id is not None:
        from qmark.modules.documents.models import Document
        from qmark.modules.links.models import QuestionDocumentLink

        statement = statement.join(
            QuestionDocumentLink, QuestionDocumentLink.question_id == Question.id
        ).join(Document, Document.id == QuestionDocumentLink.document_id).where(
            Document.deleted_at.is_(None)
        )
        if query.document_id is not None:
            statement = statement.where(QuestionDocumentLink.document_id == query.document_id)
        if query.section_anchor is not None:
            statement = statement.where(QuestionDocumentLink.section_anchor == query.section_anchor)
        if query.category_id is not None:
            statement = statement.where(Document.category_id == query.category_id)
    return list(session.scalars(statement.distinct().order_by(Question.id)).all())


def question_to_out(session: Session, question: Question) -> QuestionOut:
    """公开转换入口，供路由组装响应。"""
    return _to_out(session, question)
