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
    """分类响应模型。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sort_order: int
    is_system: bool
    created_at: datetime
    updated_at: datetime
