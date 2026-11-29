"""关联粒度封闭集合，供校验层与持久化层共用。"""

from enum import StrEnum


class LinkScope(StrEnum):
    """题目关联到整篇文档或具体章节。"""

    DOCUMENT = "document"
    SECTION = "section"
