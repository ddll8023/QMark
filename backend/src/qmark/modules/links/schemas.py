"""题目与文档关联模块的 HTTP 输入输出模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from qmark.modules.links.enums import LinkScope


class LinkTargetRequest(BaseModel):
    """单条关联目标：整篇文档或指定章节。"""

    document_id: int
    link_scope: LinkScope
    section_anchor: str | None = None
    section_title: str | None = None

    @model_validator(mode="after")
    def require_anchor_for_section(self) -> "LinkTargetRequest":
        """章节粒度必须提供锚点，整篇文档粒度忽略锚点字段。"""
        if self.link_scope is LinkScope.SECTION and not self.section_anchor:
            raise ValueError("章节关联必须提供 section_anchor")
        return self


class LinkListRequest(BaseModel):
    """题目关联的批量设置；空列表表示清空关联。"""

    question_id: int
    links: list[LinkTargetRequest] = Field(default_factory=list)


class LinkIdRequest(BaseModel):
    """按标识定位关联记录。"""

    id: int


class LinkQueryRequest(BaseModel):
    """按文档或题目筛选关联。"""

    question_id: int | None = None
    document_id: int | None = None
    section_anchor: str | None = None


class LinkOut(BaseModel):
    """关联响应模型。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    document_id: int
    link_scope: LinkScope
    section_anchor: str
    section_title: str | None
    created_at: datetime
