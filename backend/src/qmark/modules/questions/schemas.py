"""题库模块的 HTTP 输入输出模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal["single_choice", "short_answer", "concept_derivation"]
LinkFilter = Literal["all", "linked", "unlinked"]
# 列表排序：题目序号（id）正序、倒序，或在当前筛选结果内乱序。
SortOrder = Literal["asc", "desc", "random"]


class OptionIn(BaseModel):
    """单选选项：key 为展示与比对用的标识（A/B/C…），content 为选项正文。"""

    key: str = Field(min_length=1, max_length=8)
    content: str = Field(min_length=1)


class LinkIn(BaseModel):
    """一条关联：文档 + 可选的小标题锚点；锚点为空串表示只关联整篇文档。"""

    document_id: int
    section_anchor: str = ""


class QuestionCreateRequest(BaseModel):
    """新建题目：题目字段与关联一次提交，避免出现「题已入库但没关联」的中间态。"""

    category_id: int
    type: QuestionType
    stem: str = Field(min_length=1)
    options: list[OptionIn] = Field(default_factory=list)
    answer: str = Field(min_length=1)
    analysis: str = ""
    links: list[LinkIn] = Field(default_factory=list)


class QuestionUpdateRequest(BaseModel):
    """更新题目；links 为 None 表示不动关联，传空数组表示解绑全部。"""

    id: int
    category_id: int | None = None
    type: QuestionType | None = None
    stem: str | None = None
    options: list[OptionIn] | None = None
    answer: str | None = None
    analysis: str | None = None
    links: list[LinkIn] | None = None


class QuestionFilterRequest(BaseModel):
    """列表筛选：知识库、文档、小标题三级，叠加题型、关键词、关联状态与归档范围；排序按题目序号（`id`）正序 / 倒序，或 `random` 在当前筛选结果内乱序、由 `seed` 固定这一轮的顺序；结果按 `page` / `page_size` 分页。"""

    category_id: int | None = None
    document_id: int | None = None
    section_anchor: str | None = None
    type: QuestionType | None = None
    keyword: str = ""
    linked: LinkFilter = "all"
    # 只看归档待删除（原文全部进回收站）的题目；默认排除。
    archived: bool = False
    # 按题目序号排序：desc 新题在前（默认），asc 旧题在前；random 见下。
    order: SortOrder = "desc"
    # 乱序种子：同一 seed 下洗牌结果固定，翻页与上一题 / 下一题才不会重复或漏题；
    # 换 seed 即重洗。只在 order=random 时参与排序。
    seed: int = 0
    # 分页：页码从 1 起；上限 200 供阅读侧整篇取题，再大就该改成分页消费。
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class QuestionIdRequest(BaseModel):
    """按标识定位题目。"""

    id: int


class QuestionImportanceRequest(BaseModel):
    """调整题目重要性：只接受 ±1 的增量，取值范围由后续加权方决定，这里不做夹取。"""

    id: int
    delta: Literal[-1, 1]


class OptionOut(BaseModel):
    """选项响应模型。"""

    key: str
    content: str


class LinkOut(BaseModel):
    """关联响应模型：附带文档标题与分类，供前端反跳回原文。"""

    document_id: int
    document_title: str
    category_id: int
    section_anchor: str
    section_title: str
    # 文档是否已在回收站：为真时前端只展示不跳转。
    document_deleted: bool = False


class QuestionSummary(BaseModel):
    """列表响应：不含答案与解析，避免列表接口把主观题答案整批传出。"""

    id: int
    category_id: int
    category_name: str | None
    type: QuestionType
    stem: str
    links: list[LinkOut]
    # 重要性评判：默认 0，供随机出题等后续模块加权参考。
    importance: int = 0
    # 非空表示已归档待删除：关联文档全部进了回收站。
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class QuestionOut(QuestionSummary):
    """详情响应：含选项、答案与解析。"""

    options: list[OptionOut]
    answer: str
    analysis: str


class QuestionPage(BaseModel):
    """列表响应：分页切片 + 命中总数，`total` 供前端算页数、题量与练习位置。"""

    items: list[QuestionSummary]
    total: int
    page: int
    page_size: int
