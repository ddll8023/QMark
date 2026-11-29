"""文档模块的 HTTP 输入输出模型与大纲结构。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HeadingOut(BaseModel):
    """章节大纲条目，anchor 为源文标记中的 UUID。"""

    anchor: str
    level: int
    title: str


class DocumentCreateRequest(BaseModel):
    """新建文档请求。"""

    category_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    content: str = ""


class DocumentUpdateRequest(BaseModel):
    """更新文档请求，content 传入时重新解析大纲。"""

    id: int
    category_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = None


class DocumentIdRequest(BaseModel):
    """按标识定位文档。"""

    id: int


class DocumentFilterRequest(BaseModel):
    """文档列表筛选条件。"""

    category_id: int | None = None


class DocumentOut(BaseModel):
    """文档响应模型，大纲由 headings_json 解析后返回。"""

    id: int
    category_id: int | None
    title: str
    content: str
    headings: list[HeadingOut]
    created_at: datetime
    updated_at: datetime
