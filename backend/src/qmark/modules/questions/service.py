"""题库业务用例：题目 CRUD、关联维护、JSON 录题、层级失效、小节标题快照同步与归档重算。"""

import json
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import delete, exists, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.categories.models import Category
from qmark.modules.categories.service import inbox_id
from qmark.modules.documents import outline
from qmark.modules.documents.models import Document
from qmark.modules.questions.models import Question, QuestionLink
from qmark.modules.questions.schemas import (
    ImportJsonRequest,
    LinkIn,
    LinkOut,
    OptionIn,
    OptionOut,
    QuestionCreateRequest,
    QuestionFilterRequest,
    QuestionOut,
    QuestionSummary,
    QuestionType,
    QuestionUpdateRequest,
)

CHOICE_TYPES = {"single_choice"}
MAX_OPTIONS = 8


def _utcnow() -> datetime:
    """与 SQLite CURRENT_TIMESTAMP 一致：写入无时区的 UTC 时间。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _parse_options(raw: str) -> list[OptionIn]:
    """把库里的选项 JSON 还原为模型；格式异常时视为无选项，由校验拦截。"""
    try:
        data = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    options: list[OptionIn] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key", "")).strip()
        content = str(item.get("content", "")).strip()
        if key and content:
            options.append(OptionIn(key=key, content=content))
    return options


def _dump_options(options: list[OptionIn]) -> str:
    """选项落库为稳定结构，键序固定便于比对与导出。"""
    return json.dumps([{"key": item.key, "content": item.content} for item in options], ensure_ascii=False)


def _validate_content(
    question_type: QuestionType, options: list[OptionIn], answer: str
) -> list[OptionIn]:
    """按题型校验选项与答案，返回清洗后的选项列表。

    单选要求至少两个选项、标识不重复且答案命中某个标识；其余题型的答案
    是参考文本，选项一律清空——留着只会让「简答题有四个选项」这种脏数据流传。
    """
    if not answer.strip():
        raise DomainError("答案不能为空")
    if question_type not in CHOICE_TYPES:
        return []
    if len(options) < 2:
        raise DomainError("单选题至少需要两个选项")
    if len(options) > MAX_OPTIONS:
        raise DomainError(f"单选题最多 {MAX_OPTIONS} 个选项")
    keys = [item.key for item in options]
    if len(set(keys)) != len(keys):
        raise DomainError("选项标识不能重复")
    if answer.strip() not in keys:
        raise DomainError("答案必须是选项标识之一")
    return options


def _resolve_category(session: Session, category_id: int) -> int:
    """校验题目归属的知识库存在。"""
    if session.get(Category, category_id) is None:
        raise DomainError("知识库不存在")
    return category_id


def _normalize_links(
    session: Session, links: list[LinkIn], question_id: int | None = None
) -> list[tuple[int, str, str]]:
    """校验并去重关联，返回 (文档标识, 锚点, 小标题快照)。

    锚点必须命中该文档当前的大纲：小标题被改名时锚点不变，因此命中即可；
    命不中说明关联已失效，写入阶段直接拒绝，而不是留一条跳不过去的关联。

    文档已进回收站时，只放行「该题已存在的同一条关联」——归档题的原文可能被恢复，
    保留关联即可在恢复时自动取消归档；新建或新增关联仍拒绝。
    """
    normalized: list[tuple[int, str, str]] = []
    seen: set[tuple[int, str]] = set()
    existing: set[tuple[int, str]] = set()
    if question_id is not None:
        existing = {
            (row.document_id, row.section_anchor)
            for row in session.scalars(
                select(QuestionLink).where(QuestionLink.question_id == question_id)
            )
        }
    for link in links:
        anchor = (link.section_anchor or "").strip()
        key = (link.document_id, anchor)
        if key in seen:
            continue
        seen.add(key)
        document = session.get(Document, link.document_id)
        if document is None:
            raise DomainError("关联的文档不存在")
        if document.deleted_at is not None and key not in existing:
            raise DomainError("关联的文档已在回收站")
        title = ""
        if anchor:
            match = next(
                (
                    item
                    for item in outline.from_json(document.headings_json)
                    if item.get("anchor") == anchor
                ),
                None,
            )
            if match is None:
                raise DomainError("该文档没有对应的小标题")
            title = str(match.get("title") or "")
        normalized.append((document.id, anchor, title))
    return normalized


def _replace_links(session: Session, question_id: int, links: list[tuple[int, str, str]]) -> None:
    """全量替换关联：先清后写，语义与前端提交的完整列表一致。"""
    session.execute(delete(QuestionLink).where(QuestionLink.question_id == question_id))
    for document_id, anchor, title in links:
        session.add(
            QuestionLink(
                question_id=question_id,
                document_id=document_id,
                section_anchor=anchor,
                section_title=title,
            )
        )


def _link_rows(session: Session, question_ids: list[int]) -> dict[int, list[LinkOut]]:
    """一次取回这批题目的全部关联，按题目分组，避免逐题查询。"""
    grouped: dict[int, list[LinkOut]] = defaultdict(list)
    if not question_ids:
        return grouped
    rows = session.execute(
        select(QuestionLink, Document, Document.deleted_at)
        .join(Document, QuestionLink.document_id == Document.id)
        .where(QuestionLink.question_id.in_(question_ids))
        .order_by(QuestionLink.document_id, QuestionLink.section_anchor)
    ).all()
    for link, document, deleted_at in rows:
        grouped[link.question_id].append(
            LinkOut(
                document_id=document.id,
                document_title=document.title,
                category_id=document.category_id or 0,
                section_anchor=link.section_anchor,
                section_title=link.section_title,
                document_deleted=deleted_at is not None,
            )
        )
    return grouped


def _to_summary(question: Question, category_name: str | None, links: list[LinkOut]) -> QuestionSummary:
    """组装列表项：不携带答案与解析，列表接口不整批外泄主观题答案。"""
    return QuestionSummary(
        id=question.id,
        category_id=question.category_id,
        category_name=category_name,
        type=question.type,  # type: ignore[arg-type]
        stem=question.stem,
        links=links,
        archived_at=question.archived_at,
        created_at=question.created_at,
        updated_at=question.updated_at,
    )


def list_questions(session: Session, query: QuestionFilterRequest) -> list[QuestionSummary]:
    """按知识库、文档、小标题三级与题型、关键词、关联状态与归档范围筛选题目。"""
    statement = select(Question, Category.name).outerjoin(Category, Question.category_id == Category.id)
    if query.category_id is not None:
        statement = statement.where(Question.category_id == query.category_id)
    if query.type is not None:
        statement = statement.where(Question.type == query.type)
    keyword = query.keyword.strip()
    if keyword:
        pattern = f"%{keyword}%"
        statement = statement.where(Question.stem.like(pattern) | Question.analysis.like(pattern))
    if query.document_id is not None:
        condition = [QuestionLink.document_id == query.document_id]
        if query.section_anchor is not None:
            condition.append(QuestionLink.section_anchor == query.section_anchor)
        subquery = select(QuestionLink.question_id).where(*condition)
        statement = statement.where(Question.id.in_(subquery))
    statement = statement.where(
        Question.archived_at.is_not(None) if query.archived else Question.archived_at.is_(None)
    )
    if query.linked == "linked":
        statement = statement.where(exists().where(QuestionLink.question_id == Question.id))
    elif query.linked == "unlinked":
        statement = statement.where(~exists().where(QuestionLink.question_id == Question.id))

    rows = session.execute(statement.order_by(Question.updated_at.desc(), Question.id.desc())).all()
    links = _link_rows(session, [question.id for question, _ in rows])
    return [_to_summary(question, name, links.get(question.id, [])) for question, name in rows]


def get_question(session: Session, question_id: int) -> Question:
    """按标识取题目，不存在时抛出异常。"""
    question = session.get(Question, question_id)
    if question is None:
        raise NotFoundError("题目不存在")
    return question


def question_to_out(session: Session, question: Question) -> QuestionOut:
    """组装详情响应：分类名与关联列表都补齐，供前端直接渲染。"""
    category = session.get(Category, question.category_id)
    links = _link_rows(session, [question.id]).get(question.id, [])
    summary = _to_summary(question, category.name if category else None, links)
    return QuestionOut(
        **summary.model_dump(),
        options=[OptionOut(key=item.key, content=item.content) for item in _parse_options(question.options_json)],
        answer=question.answer,
        analysis=question.analysis,
    )


def create_question(session: Session, payload: QuestionCreateRequest) -> Question:
    """新建题目并写入关联；题目与关联同一事务，不产生半成品。"""
    options = _validate_content(payload.type, payload.options, payload.answer)
    with session.begin():
        category_id = _resolve_category(session, payload.category_id)
        links = _normalize_links(session, payload.links)
        question = Question(
            category_id=category_id,
            type=payload.type,
            stem=payload.stem.strip(),
            options_json=_dump_options(options),
            answer=payload.answer.strip(),
            analysis=payload.analysis.strip(),
        )
        session.add(question)
        session.flush()
        _replace_links(session, question.id, links)
    return question


def update_question(session: Session, payload: QuestionUpdateRequest) -> Question:
    """更新题目字段与关联；未提供的字段保持不变，links 传空数组即清空关联。"""
    with session.begin():
        question = session.get(Question, payload.id)
        if question is None:
            raise NotFoundError("题目不存在")

        question_type: QuestionType = payload.type or question.type  # type: ignore[assignment]
        options = payload.options if payload.options is not None else _parse_options(question.options_json)
        answer = payload.answer if payload.answer is not None else question.answer
        checked = _validate_content(question_type, options, answer)

        if payload.category_id is not None:
            question.category_id = _resolve_category(session, payload.category_id)
        if payload.stem is not None:
            question.stem = payload.stem.strip()
        question.type = question_type
        question.options_json = _dump_options(checked)
        question.answer = answer.strip()
        if payload.analysis is not None:
            question.analysis = payload.analysis.strip()
        if payload.links is not None:
            _replace_links(
                session, question.id, _normalize_links(session, payload.links, question.id)
            )
    return question


def delete_question(session: Session, question_id: int) -> None:
    """物理删除题目及其关联；题目没有子节点，不需要回收站。"""
    with session.begin():
        question = session.get(Question, question_id)
        if question is None:
            raise NotFoundError("题目不存在")
        session.execute(delete(QuestionLink).where(QuestionLink.question_id == question_id))
        session.delete(question)


def import_json(session: Session, payload: ImportJsonRequest) -> Question:
    """解析单题 JSON 后走与表单完全相同的校验与写入路径。"""
    try:
        data = json.loads(payload.raw)
    except json.JSONDecodeError as exc:
        raise DomainError(f"JSON 解析失败：第 {exc.lineno} 行 {exc.msg}") from exc
    if not isinstance(data, dict):
        raise DomainError("JSON 顶层必须是对象")

    question_type = data.get("type")
    if question_type not in {"single_choice", "short_answer", "concept_derivation"}:
        raise DomainError("type 必须是 single_choice / short_answer / concept_derivation 之一")
    options = data.get("options") or []
    if not isinstance(options, list):
        raise DomainError("options 必须是数组")

    request = QuestionCreateRequest(
        category_id=payload.category_id,
        type=question_type,
        stem=str(data.get("stem") or ""),
        options=[
            OptionIn(key=str(item.get("key", "")).strip(), content=str(item.get("content", "")).strip())
            for item in options
            if isinstance(item, dict) and item.get("key") and item.get("content")
        ],
        answer=str(data.get("answer") or ""),
        analysis=str(data.get("analysis") or ""),
        links=payload.links,
    )
    return create_question(session, request)


def linked_question_ids(session: Session, document_ids: list[int]) -> list[int]:
    """返回与这批文档有关联的题目标识；彻底删除文档前需先取，解绑后就查不到了。"""
    if not document_ids:
        return []
    return list(
        session.scalars(
            select(QuestionLink.question_id)
            .where(QuestionLink.document_id.in_(document_ids))
            .distinct()
        )
    )


def refresh_archive_for_questions(session: Session, question_ids: list[int]) -> None:
    """按「是否还有未删除文档的关联」重算归档状态，调用方须持有事务。

    仍有存活关联 → 清空归档（文档恢复后自动回到正常列表）；一条都不剩 → 写入归档时间。
    归档只改变可见性，不删除题目；「待删除」由用户确认后走 /questions/delete。
    """
    if not question_ids:
        return
    active = set(
        session.scalars(
            select(QuestionLink.question_id)
            .join(Document, QuestionLink.document_id == Document.id)
            .where(QuestionLink.question_id.in_(question_ids), Document.deleted_at.is_(None))
            .distinct()
        )
    )
    for question_id in set(question_ids):
        question = session.get(Question, question_id)
        if question is None:
            continue
        if question_id in active:
            question.archived_at = None
        elif question.archived_at is None:
            question.archived_at = _utcnow()


def refresh_archive_for_documents(session: Session, document_ids: list[int]) -> None:
    """文档进出回收站后的归档重算入口，供文档服务调用。"""
    refresh_archive_for_questions(session, linked_question_ids(session, document_ids))


def sync_link_titles(session: Session, document_id: int, headings: list[outline.Heading]) -> None:
    """文档正文保存后刷新关联的小节标题快照，供文档服务调用，须持有事务。

    锚点与标题文字解耦：改标题不换锚点，关联本身仍然有效，只需把新标题写回快照，
    否则题目列表和阅读侧会一直显示旧小节名。锚点已失效（标题被删）的行保留旧快照，
    既能让界面提示来源小节已不存在，也让 _normalize_links 在下次编辑时如实拒绝。
    """
    titles = {heading.anchor: heading.title for heading in headings}
    if not titles:
        return
    rows = session.scalars(
        select(QuestionLink).where(QuestionLink.document_id == document_id)
    ).all()
    for row in rows:
        title = titles.get(row.section_anchor)
        if title is not None and title != row.section_title:
            row.section_title = title


def move_questions_to_inbox(session: Session, category_id: int) -> None:
    """删除知识库时把其下题目迁入暂存箱，题目本身不删除。"""
    session.execute(
        update(Question).where(Question.category_id == category_id).values(category_id=inbox_id(session))
    )


def detach_document(session: Session, document_id: int) -> None:
    """彻底删除文档前清掉关联；题目保留，只是失去这条来源。"""
    session.execute(delete(QuestionLink).where(QuestionLink.document_id == document_id))
