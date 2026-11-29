"""题库模块的 HTTP 输入输出模型与单题 JSON 校验。"""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from qmark.modules.links.schemas import LinkOut, LinkTargetRequest
from qmark.modules.questions.enums import QuestionType


class OptionIn(BaseModel):
    """单选题选项。"""

    key: str = Field(min_length=1, max_length=8)
    content: str = Field(min_length=1)


class QuestionFields(BaseModel):
    """题目本体字段，供直接录入与 JSON 录入共用。"""

    type: QuestionType
    stem: str = Field(min_length=1)
    options: list[OptionIn] | None = None
    answer: str = Field(min_length=1)
    analysis: str | None = None

    @model_validator(mode="after")
    def validate_choice(self) -> "QuestionFields":
        """单选题校验选项数量、key 唯一性及答案归属。"""
        if self.type is not QuestionType.SINGLE_CHOICE:
            return self
        if not self.options or len(self.options) < 2:
            raise ValueError("单选题至少需要 2 个选项")
        keys = [option.key for option in self.options]
        if len(keys) != len(set(keys)):
            raise ValueError("选项 key 不可重复")
        if self.answer not in keys:
            raise ValueError("answer 必须匹配 options 中的某个 key")
        return self


class QuestionImportJsonRequest(BaseModel):
    """单题 JSON 文本录入请求。"""

    payload: str = Field(min_length=1)
    links: list[LinkTargetRequest] = Field(default_factory=list)


class QuestionCreateRequest(QuestionFields):
    """直接录入新题请求。"""

    links: list[LinkTargetRequest] = Field(default_factory=list)


class QuestionUpdateRequest(QuestionFields):
    """编辑题目请求。"""

    id: int


class QuestionIdRequest(BaseModel):
    """按标识定位题目。"""

    id: int


class QuestionQueryRequest(BaseModel):
    """按分类、文档、章节或题型筛选题目。"""

    category_id: int | None = None
    document_id: int | None = None
    section_anchor: str | None = None
    type: QuestionType | None = None


class QuestionOut(BaseModel):
    """题目响应模型，含关联的文档/章节列表。"""

    id: int
    type: QuestionType
    stem: str
    options: list[OptionIn] | None
    answer: str
    analysis: str | None
    links: list[LinkOut]
    created_at: datetime
    updated_at: datetime
