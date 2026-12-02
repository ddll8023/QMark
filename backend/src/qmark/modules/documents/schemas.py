"""文档模块的 HTTP 输入输出模型与大纲结构。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SortField = Literal["updated_at", "created_at", "title"]
SortDirection = Literal["asc", "desc"]


class HeadingOut(BaseModel):
    """章节大纲条目，anchor 为源文标记中的 UUID。"""

    anchor: str
    level: int
    title: str


class DocumentCreateRequest(BaseModel):
    """新建文档请求，parent_id 指定同分类的父文档；is_group 为真时创建目录分组。"""

    category_id: int | None = None
    parent_id: int | None = None
    sort_order: int = 0
    is_group: bool = False
    title: str = Field(min_length=1, max_length=200)
    content: str = ""


class DocumentUpdateRequest(BaseModel):
    """更新文档请求，content 传入时重新解析大纲；parent_id 与 sort_order 用于移动与同级排序。"""

    id: int
    category_id: int | None = None
    parent_id: int | None = None
    sort_order: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = None


class DocumentIdRequest(BaseModel):
    """按标识定位文档。"""

    id: int


class DocumentReorderRequest(BaseModel):
    """拖拽排序请求：把 id 挂到 parent_id 下，并按 ordered_ids 的顺序重写同级 sort_order。"""

    id: int
    parent_id: int | None = None
    # 目标父级的完整同级顺序（含被移动文档自身），由前端按当前树顺序算出。
    ordered_ids: list[int] = Field(min_length=1)


class DocumentIdsRequest(BaseModel):
    """批量文档操作的目标集合。"""

    ids: list[int] = Field(min_length=1)


class DocumentFilterRequest(BaseModel):
    """文档列表筛选条件：分类维度、回收站视图与排序。"""

    category_id: int | None = None
    deleted: bool = False
    sort_by: SortField = "updated_at"
    sort_dir: SortDirection = "desc"


class DocumentSummary(BaseModel):
    """列表响应模型：只含展示所需字段，不含正文与大纲数组。"""

    id: int
    category_id: int
    category_name: str | None
    parent_id: int | None
    sort_order: int
    child_count: int
    is_group: bool
    title: str
    excerpt: str
    word_count: int
    section_count: int
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ImportItem(BaseModel):
    """导入成功的文档标识与标题，供前端刷新列表后定位首篇。"""

    id: int
    title: str


class ImportIssue(BaseModel):
    """未导入的单个文件：name 为上传时的原始文件名，reason 为可直接展示的原因。"""

    name: str
    reason: str


class ImportOut(BaseModel):
    """批量导入结果：写入、同名跳过与校验失败三组互不重叠。"""

    imported: list[ImportItem]
    skipped: list[ImportIssue]
    failed: list[ImportIssue]


class DocumentOut(BaseModel):
    """文档响应模型，大纲由 headings_json 解析后返回。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    parent_id: int | None
    sort_order: int
    is_group: bool
    title: str
    content: str
    excerpt: str
    word_count: int
    headings: list[HeadingOut]
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
