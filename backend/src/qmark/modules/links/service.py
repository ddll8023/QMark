"""关联业务用例：批量设置、查询与按文档清理。"""

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from qmark.core.exceptions import ConflictError, DomainError, NotFoundError
from qmark.modules.documents import outline
from qmark.modules.documents.models import Document
from qmark.modules.links.enums import LinkScope
from qmark.modules.links.models import QuestionDocumentLink
from qmark.modules.links.schemas import LinkOut, LinkQueryRequest, LinkTargetRequest
from qmark.modules.questions.models import Question

# 依赖方向说明：links 仅读取 documents/questions 的模型做存在性校验，不调用其服务。


def _validate_target(session: Session, question_id: int, target: LinkTargetRequest) -> tuple[str, str | None]:
    """校验题目与文档存在、文档不在回收站，章节锚点需在文档大纲快照中。"""
    if session.get(Question, question_id) is None:
        raise NotFoundError("题目不存在")
    document = session.get(Document, target.document_id)
    if document is None:
        raise NotFoundError("文档不存在")
    if document.deleted_at is not None:
        raise DomainError("文档已移入回收站，无法建立关联")
    if target.link_scope is LinkScope.DOCUMENT:
        return "", target.section_title
    anchor = target.section_anchor or ""
    headings = outline.from_json(document.headings_json)
    if not any(isinstance(item, dict) and item.get("anchor") == anchor for item in headings):
        raise DomainError("章节锚点在文档中不存在")
    return anchor, target.section_title or next(
        (str(item.get("title")) for item in headings if isinstance(item, dict) and item.get("anchor") == anchor),
        None,
    )


def set_links_in_session(
    session: Session, question_id: int, targets: list[LinkTargetRequest]
) -> list[QuestionDocumentLink]:
    """全量替换题目关联，由调用方事务持有，不自行提交。"""
    if session.get(Question, question_id) is None:
        raise NotFoundError("题目不存在")
    session.execute(delete(QuestionDocumentLink).where(QuestionDocumentLink.question_id == question_id))
    created: list[QuestionDocumentLink] = []
    for target in targets:
        anchor, title = _validate_target(session, question_id, target)
        link = QuestionDocumentLink(
            question_id=question_id,
            document_id=target.document_id,
            link_scope=target.link_scope.value,
            section_anchor=anchor,
            section_title=title,
        )
        session.add(link)
        created.append(link)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ConflictError("关联记录重复") from exc
    return created


def set_links(session: Session, question_id: int, targets: list[LinkTargetRequest]) -> list[QuestionDocumentLink]:
    """独立设置关联的用例入口，自行持有事务。"""
    with session.begin():
        return set_links_in_session(session, question_id, targets)


def list_links(session: Session, query: LinkQueryRequest) -> list[QuestionDocumentLink]:
    """按题目、文档或章节锚点筛选关联记录。"""
    statement = select(QuestionDocumentLink)
    if query.question_id is not None:
        statement = statement.where(QuestionDocumentLink.question_id == query.question_id)
    if query.document_id is not None:
        statement = statement.where(QuestionDocumentLink.document_id == query.document_id)
    if query.section_anchor is not None:
        statement = statement.where(QuestionDocumentLink.section_anchor == query.section_anchor)
    return list(session.scalars(statement.order_by(QuestionDocumentLink.id)).all())


def delete_link(session: Session, link_id: int) -> None:
    """按标识删除单条关联。"""
    with session.begin():
        link = session.get(QuestionDocumentLink, link_id)
        if link is None:
            raise NotFoundError("关联不存在")
        session.delete(link)


def delete_by_document(session: Session, document_id: int) -> None:
    """按文档清理关联，由调用方事务持有，不自行提交。"""
    session.execute(delete(QuestionDocumentLink).where(QuestionDocumentLink.document_id == document_id))


def delete_by_question(session: Session, question_id: int) -> None:
    """按题目清理关联，由调用方事务持有，不自行提交。"""
    session.execute(delete(QuestionDocumentLink).where(QuestionDocumentLink.question_id == question_id))


def to_out(link: QuestionDocumentLink) -> LinkOut:
    """把 ORM 关联转换为响应模型。"""
    return LinkOut(
        id=link.id,
        question_id=link.question_id,
        document_id=link.document_id,
        link_scope=LinkScope(link.link_scope),
        section_anchor=link.section_anchor,
        section_title=link.section_title,
        created_at=link.created_at,
    )
