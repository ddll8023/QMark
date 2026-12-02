"""分类模块的 HTTP 输入输出模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreateRequest(BaseModel):
    """创建分类请求。"""

    name: str = Field(min_length=1, max_length=100)
    sort_order: int = 0


class CategoryUpdateRequest(BaseModel):
    """更新分类请求，未提供的字段保持不变。"""

    id: int
    name: str | None = Field(default=None, min_length=1, max_length=100)
    sort_order: int | None = None


class CategoryIdRequest(BaseModel):
    """按标识定位分类。"""

    id: int


class CategoryOut(BaseModel):
    """分类响应模型；doc_count 与 last_updated_at 为列表页展示用的聚合值。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sort_order: int
    is_system: bool
    created_at: datetime
    updated_at: datetime
    # 未删除的文档数（不含分组节点），首页卡片与列表页共用。
    doc_count: int = 0
    # 该分类下文档的最近更新时间；空分类为 None。
    last_updated_at: datetime | None = None
