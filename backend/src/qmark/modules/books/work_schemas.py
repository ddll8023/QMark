"""作品管理入参；作品文本版本与书籍的下载版本相互独立。"""

from typing import Literal

from pydantic import BaseModel, Field

from .author_schemas import Identity as Identity, Search
from .schemas import BookAuthorIn


class Filter(Search):
    deleted: bool = False
    author_id: int | None = Field(default=None, gt=0)
    book_id: int | None = Field(default=None, gt=0)
    shelf_id: int | None = Field(default=None, gt=0)
    kind: str = Field(default="", max_length=64)
    tag: str = Field(default="", max_length=128)


class Version(BaseModel):
    id: int | None = Field(default=None, gt=0)
    label: str = Field(default="", max_length=191)
    source: str = Field(default="", max_length=512)
    content: str = Field(max_length=4_000_000)


class Draft(BaseModel):
    id: int | None = Field(default=None, gt=0)
    title: str = Field(min_length=1, max_length=255)
    kind: str = Field(default="", max_length=64)
    authors: list[BookAuthorIn] = Field(default_factory=list, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=100)
    shelf_ids: list[int] = Field(default_factory=list, max_length=200)
    texts: list[Version] = Field(min_length=1, max_length=100)


class Import(BaseModel):
    items: list[Draft] = Field(min_length=1, max_length=500)


class Batch(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    action: Literal["delete", "restore", "purge"]
