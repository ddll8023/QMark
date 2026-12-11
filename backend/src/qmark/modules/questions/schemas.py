"""题库模块的 HTTP 输入输出模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal["single_choice", "short_answer", "concept_derivation"]
LinkFilter = Literal["all", "linked", "unlinked"]
# 列表排序：题目序号（id）正序 / 倒序。乱序已由出题承接，不再作为列表排序暴露。
SortOrder = Literal["asc", "desc"]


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
    """列表筛选：知识库、文档、小标题三级，叠加题型、关键词、关联状态与归档范围；排序按题目序号（`id`）正序 / 倒序，结果按 `page` / `page_size` 分页。"""

    category_id: int | None = None
    document_id: int | None = None
    section_anchor: str | None = None
    type: QuestionType | None = None
    keyword: str = ""
    linked: LinkFilter = "all"
    # 只看归档待删除（原文全部进回收站）的题目；默认排除。
    archived: bool = False
    # 按题目序号排序：desc 新题在前（默认），asc 旧题在前。
    order: SortOrder = "desc"
    # 分页：页码从 1 起；上限 200 供阅读侧整篇取题，再大就该改成分页消费。
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class QuizRequest(BaseModel):
    """出题：在题库当前筛选范围内抽题成一轮。

    筛选字段与 `QuestionFilterRequest` 同名同义，前端可直接沿用已持有的筛选状态；
    题型用 `types` 多选（空列表表示全部），因为「仅主观」要同时含简答与概念/推导。
    `count` 是期望题量，实际返回 min(count, 命中数)；`seed` 由前端每轮重抽一次，
    同一 seed 下抽出的题与顺序固定，退出本轮即丢弃，不落库。
    """

    category_id: int | None = None
    document_id: int | None = None
    section_anchor: str | None = None
    types: list[QuestionType] = Field(default_factory=list)
    keyword: str = ""
    linked: LinkFilter = "all"
    count: int = Field(default=10, ge=1, le=200)
    # 按 `importance` 加权：权重 = max(1, 1 + importance)，保证负重要性的题也抽得中；
    # 关闭时全部等概率。一期只按重要性加权，不引入难度、标签等其它因子。
    weighted: bool = True
    seed: int = 0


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
    # 重要性评判：默认 0；出题加权用，权重为 max(1, 1 + importance)。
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


class QuizPage(BaseModel):
    """出题响应：整轮题目（含答案与解析）+ 命中总数与请求题量。

    答案随题一次下发，判分在前端完成——个人单机场景不设防作弊边界，少一次往返更重要。
    `total < requested` 表示实际抽到的题少于请求；前端在设置弹窗按题库命中数预估并提示，
    响应返回两者供调用方判断。
    """

    items: list[QuestionOut]
    total: int
    requested: int
