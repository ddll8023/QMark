"""书库人物检索与资料编辑契约。"""

from pydantic import BaseModel, Field


class Identity(BaseModel):
    id: int = Field(gt=0)


class Search(BaseModel):
    keyword: str = Field(default="", max_length=191)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=30, ge=1, le=100)


class Profile(BaseModel):
    id: int | None = Field(default=None, gt=0)
    name: str = Field(min_length=1, max_length=191)
    aliases: str = Field(default="", max_length=512)
    lifespan: str = Field(default="", max_length=128)
    bio: str = Field(default="", max_length=4000)
