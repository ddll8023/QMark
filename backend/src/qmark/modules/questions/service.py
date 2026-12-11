"""题库业务用例：题目 CRUD、关联维护、层级失效、小节标题快照同步、分页取页、重要性调整、按筛选范围出题、归档批量清理与归档重算。"""

import json
import random
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.orm import Session

from qmark.core.exceptions import DomainError, NotFoundError
from qmark.modules.categories.models import Category
from qmark.modules.categories.service import inbox_id
from qmark.modules.documents import outline
from qmark.modules.documents.models import Document
from qmark.modules.questions.models import Question, QuestionLink
from qmark.modules.questions.schemas import (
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
    QuizRequest,
)

CHOICE_TYPES = {"single_choice"}
MAX_OPTIONS = 8


def _utcnow() -> datetime:
    """与库内默认值一致：写入无时区的 UTC 时间。"""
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
        importance=question.importance,
        archived_at=question.archived_at,
        created_at=question.created_at,
        updated_at=question.updated_at,
    )


def _to_out(question: Question, category_name: str | None, links: list[LinkOut]) -> QuestionOut:
    """在列表项之上补齐选项、答案与解析，供详情与出题共用。"""
    return QuestionOut(
        **_to_summary(question, category_name, links).model_dump(),
        options=[
            OptionOut(key=item.key, content=item.content)
            for item in _parse_options(question.options_json)
        ],
        answer=question.answer,
        analysis=question.analysis,
    )


def _list_conditions(query: QuestionFilterRequest) -> list:
    """把筛选条件收成一组 WHERE 表达式，计数与取页共用，避免两处各写一遍走偏。"""
    conditions: list = []
    if query.category_id is not None:
        conditions.append(Question.category_id == query.category_id)
    if query.type is not None:
        conditions.append(Question.type == query.type)
    keyword = query.keyword.strip()
    if keyword:
        pattern = f"%{keyword}%"
        conditions.append(Question.stem.like(pattern) | Question.analysis.like(pattern))
    if query.document_id is not None:
        scope = [QuestionLink.document_id == query.document_id]
        if query.section_anchor is not None:
            scope.append(QuestionLink.section_anchor == query.section_anchor)
        conditions.append(Question.id.in_(select(QuestionLink.question_id).where(*scope)))
    conditions.append(
        Question.archived_at.is_not(None) if query.archived else Question.archived_at.is_(None)
    )
    if query.linked == "linked":
        conditions.append(exists().where(QuestionLink.question_id == Question.id))
    elif query.linked == "unlinked":
        conditions.append(~exists().where(QuestionLink.question_id == Question.id))
    return conditions


def _weighted_sample(
    ids: list[int], weights: list[float], count: int, seed: int
) -> list[int]:
    """按权重不放回抽样，返回抽中的 id 序列。

    逐次抽取：每次按当前剩余集合的权重和取一个随机落点，命中谁就把谁取出，
    下一次不再参与——不放回保证一轮内不重复。抽样放在 Python 侧而不是 SQL，
    因为跨 SQLite / MySQL 的加权随机排序没有一致写法，且个人题库量级在内存里
    抽样代价可以忽略。`seed` 固定则整轮结果固定，同一轮重新进入也能复现。
    """
    rng = random.Random(seed)
    pool = list(zip(ids, weights))
    picked: list[int] = []
    for _ in range(min(count, len(pool))):
        total = sum(weight for _, weight in pool)
        if total <= 0:
            index = rng.randrange(len(pool))
        else:
            target = rng.random() * total
            acc = 0.0
            index = len(pool) - 1
            for position, (_, weight) in enumerate(pool):
                acc += weight
                if target <= acc:
                    index = position
                    break
        picked.append(pool.pop(index)[0])
    return picked


def build_quiz(session: Session, payload: QuizRequest) -> tuple[list[QuestionOut], int]:
    """在当前筛选范围内抽一轮题，返回 (整轮题目, 命中可抽总数)。

    筛选复用 `_list_conditions`——出题与列表是同一个范围，不另写一套条件，
    否则「出题抽到的题在列表里看不到」这类漂移迟早出现。题型为多选时补一条
    `IN` 条件；归档题不参与（出题只抽正常题）。加权关闭时权重全为 1，即等概率。
    """
    conditions = _list_conditions(
        QuestionFilterRequest(
            category_id=payload.category_id,
            document_id=payload.document_id,
            section_anchor=payload.section_anchor,
            keyword=payload.keyword,
            linked=payload.linked,
            archived=False,
        )
    )
    if payload.types:
        conditions.append(Question.type.in_(payload.types))
    rows = session.execute(select(Question.id, Question.importance).where(*conditions)).all()
    total = len(rows)
    if not rows:
        return [], total
    weights = [
        max(1.0, 1.0 + float(importance or 0)) if payload.weighted else 1.0
        for _, importance in rows
    ]
    picked = _weighted_sample([item[0] for item in rows], weights, payload.count, payload.seed)
    if not picked:
        return [], total
    result = session.execute(
        select(Question, Category.name)
        .outerjoin(Category, Question.category_id == Category.id)
        .where(Question.id.in_(picked))
    ).all()
    by_id = {question.id: (question, name) for question, name in result}
    # 按抽出的顺序还原：IN 查询的结果顺序由数据库决定，不能直接当作本轮题序。
    ordered = [by_id[question_id] for question_id in picked if question_id in by_id]
    links = _link_rows(session, [question.id for question, _ in ordered])
    items = [
        _to_out(question, name, links.get(question.id, [])) for question, name in ordered
    ]
    return items, total


def list_questions(
    session: Session, query: QuestionFilterRequest
) -> tuple[list[QuestionSummary], int]:
    """按三级筛选取一页题目，返回 (当前页条目, 命中总数)。

    排序为题目序号（id），方向由 query.order 决定：序号单调唯一，翻页与
    上一题 / 下一题的顺序都随之稳定，不受改题时间影响。总数与取页同源于
    `_list_conditions`，页码越界时返回空页，由调用方夹到有效范围。
    """
    conditions = _list_conditions(query)
    offset = (query.page - 1) * query.page_size
    total = session.scalar(select(func.count(Question.id)).where(*conditions)) or 0
    rows = session.execute(
        select(Question, Category.name)
        .outerjoin(Category, Question.category_id == Category.id)
        .where(*conditions)
        .order_by(Question.id.asc() if query.order == "asc" else Question.id.desc())
        .offset(offset)
        .limit(query.page_size)
    ).all()
    links = _link_rows(session, [question.id for question, _ in rows])
    items = [_to_summary(question, name, links.get(question.id, [])) for question, name in rows]
    return items, total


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
    return _to_out(question, category.name if category else None, links)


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


def bump_importance(session: Session, question_id: int, delta: int) -> Question:
    """按增量调整题目重要性，返回调整后的题目。

    不夹取范围：这里只忠实记录用户的 ±1 调整；加权口径在出题侧确定
    （`/questions/quiz` 按 `max(1, 1 + importance)` 计算权重）。
    """
    with session.begin():
        question = session.get(Question, question_id)
        if question is None:
            raise NotFoundError("题目不存在")
        question.importance += delta
    return question


def delete_question(session: Session, question_id: int) -> None:
    """物理删除题目及其关联；题目没有子节点，不需要回收站。"""
    with session.begin():
        question = session.get(Question, question_id)
        if question is None:
            raise NotFoundError("题目不存在")
        session.execute(delete(QuestionLink).where(QuestionLink.question_id == question_id))
        session.delete(question)


def purge_archived(session: Session) -> int:
    """一次删除全部归档待删除的题目及其关联，返回删除条数。

    列表分页后前端只持有当前页，「全部清理」不能逐条按本地列表删，否则只会删掉
    眼前这一页；这里在单事务内按归档条件整体删除，语义与用户确认文案一致。
    """
    with session.begin():
        ids = list(session.scalars(select(Question.id).where(Question.archived_at.is_not(None))))
        if not ids:
            return 0
        session.execute(delete(QuestionLink).where(QuestionLink.question_id.in_(ids)))
        session.execute(delete(Question).where(Question.id.in_(ids)))
    return len(ids)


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


def refresh_archive_for_questions(session: Session, question_ids: list[int]) -> tuple[int, int]:
    """按「是否还有未删除文档的关联」重算归档状态，调用方须持有事务。

    仍有存活关联 → 清空归档（文档恢复后自动回到正常列表）；一条都不剩 → 写入归档时间。
    归档只改变可见性，不删除题目；「待删除」由用户确认后走 /questions/delete。

    返回 (转归档数, 解除归档数)，由调用方在事务提交后记录：写在这里会先于提交落日志，
    提交失败时就留下与事实相反的成功记录。
    """
    if not question_ids:
        return 0, 0
    active = set(
        session.scalars(
            select(QuestionLink.question_id)
            .join(Document, QuestionLink.document_id == Document.id)
            .where(QuestionLink.question_id.in_(question_ids), Document.deleted_at.is_(None))
            .distinct()
        )
    )
    archived = 0
    revived = 0
    for question_id in set(question_ids):
        question = session.get(Question, question_id)
        if question is None:
            continue
        if question_id in active:
            if question.archived_at is not None:
                question.archived_at = None
                revived += 1
        elif question.archived_at is None:
            question.archived_at = _utcnow()
            archived += 1
    return archived, revived


def refresh_archive_for_documents(session: Session, document_ids: list[int]) -> tuple[int, int]:
    """文档进出回收站后的归档重算入口，供文档服务调用；返回 (转归档数, 解除归档数)。"""
    return refresh_archive_for_questions(session, linked_question_ids(session, document_ids))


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


def move_questions_to_inbox(session: Session, category_id: int) -> int:
    """删除知识库时把其下题目迁入暂存箱，题目本身不删除；返回迁移条数。"""
    result = session.execute(
        update(Question).where(Question.category_id == category_id).values(category_id=inbox_id(session))
    )
    return max(result.rowcount or 0, 0)


def detach_document(session: Session, document_id: int) -> int:
    """彻底删除文档前清掉关联；题目保留，只是失去这条来源，返回解绑的关联条数。"""
    result = session.execute(delete(QuestionLink).where(QuestionLink.document_id == document_id))
    return max(result.rowcount or 0, 0)
