"""从 Markdown 正文派生列表展示所需的摘要与字数，避免列表读取时解析全文。"""

import re
from collections.abc import Iterator

from qmark.modules.documents.outline import FENCE_RE, HEADING_RE

MAX_EXCERPT = 120

BLOCK_PREFIX_RE = re.compile(r"^(?:>\s*|[-*+]\s+|\d+[.)]\s+)+")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->")
INLINE_MARK_RE = re.compile(r"\*\*|__|~~|`+|\*|_")
SPACE_RE = re.compile(r"\s+")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'-]*")


def _plain(line: str) -> str:
    """把一行 Markdown 还原为纯文本：去行首结构标记、图片与行内标记。"""
    text = BLOCK_PREFIX_RE.sub("", line)
    text = IMAGE_RE.sub("", text)
    text = LINK_RE.sub(r"\1", text)
    text = HTML_COMMENT_RE.sub("", text)
    text = INLINE_MARK_RE.sub("", text)
    return SPACE_RE.sub(" ", text).strip()


def _iter_paragraphs(content: str) -> Iterator[str]:
    """按空行切分正文段落，跳过标题行与代码块内容。"""
    buffer: list[str] = []
    fence = ""
    for raw in content.splitlines():
        line = raw.strip()
        fence_match = FENCE_RE.match(line)
        if fence_match is not None:
            marker = fence_match.group(1)[:3]
            if not fence:
                fence = marker
            elif marker == fence:
                fence = ""
            if buffer:
                yield "".join(buffer)
                buffer.clear()
            continue
        if fence:
            continue
        if not line:
            if buffer:
                yield "".join(buffer)
                buffer.clear()
            continue
        if HEADING_RE.match(line):
            if buffer:
                yield "".join(buffer)
                buffer.clear()
            continue
        text = _plain(line)
        if text:
            buffer.append(text)
    if buffer:
        yield "".join(buffer)


def summarize(content: str, limit: int = MAX_EXCERPT) -> str:
    """取首个有效段落作为摘要，超长时截断并加省略号；无正文段落时返回空串。"""
    for paragraph in _iter_paragraphs(content):
        return paragraph[:limit] + ("…" if len(paragraph) > limit else "")
    return ""


def count_words(content: str) -> int:
    """统计中文字符与英文单词总数，不计 Markdown 标记符号与空白。"""
    text = IMAGE_RE.sub("", content)
    text = LINK_RE.sub(r"\1", text)
    text = HTML_COMMENT_RE.sub("", text)
    text = INLINE_MARK_RE.sub("", text)
    return len(CJK_RE.findall(text)) + len(WORD_RE.findall(text))
