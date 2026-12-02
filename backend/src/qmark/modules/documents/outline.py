"""Markdown 标题扫描与 qmark-anchor 标记同步，产出章节大纲。"""

import json
import re
import uuid
from dataclasses import dataclass

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
ANCHOR_RE = re.compile(r"^<!--\s*qmark-anchor:\s*([0-9a-fA-F-]{36})\s*-->\s*$")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
ANCHOR_LINE = "<!-- qmark-anchor: {anchor} -->"
# 标题与标记之间允许的最大空行数：编辑器回车、格式化插件会插入空行，
# 只认紧邻下一行会把同一个标题判成新标题，只好另分配 UUID 导致关联失效。
MAX_ANCHOR_GAP = 5


@dataclass(frozen=True)
class Heading:
    """单个标题的大纲条目。"""

    anchor: str
    level: int
    title: str


def _marker_index(lines: list[str], start: int) -> int | None:
    """在标题行之后定位锚点标记，允许中间夹空行；遇到正文行即视为没有标记。"""
    for probe in range(start, min(start + MAX_ANCHOR_GAP, len(lines))):
        if ANCHOR_RE.match(lines[probe]):
            return probe
        if lines[probe].strip():
            return None
    return None


def normalize(content: str) -> tuple[str, list[Heading]]:
    """扫描正文，为缺失锚点的标题注入 UUID 标记，返回规范化正文与大纲。"""
    lines = content.splitlines()
    normalized: list[str] = []
    headings: list[Heading] = []
    seen: set[str] = set()

    index = 0
    fence = ""
    while index < len(lines):
        line = lines[index]
        fence_match = FENCE_RE.match(line)
        if fence_match is not None:
            marker = fence_match.group(1)[:3]
            if not fence:
                fence = marker
            elif marker == fence:
                fence = ""
            normalized.append(line)
            index += 1
            continue
        if fence:
            normalized.append(line)
            index += 1
            continue
        heading = HEADING_RE.match(line)
        if heading is None:
            normalized.append(line)
            index += 1
            continue

        anchor = ""
        marker = _marker_index(lines, index + 1)
        if marker is not None:
            anchor = ANCHOR_RE.match(lines[marker]).group(1)
        if not anchor or anchor in seen:
            anchor = str(uuid.uuid4())
        seen.add(anchor)

        level = len(heading.group(1))
        title = heading.group(2).strip()
        normalized.append(line)
        normalized.append(ANCHOR_LINE.format(anchor=anchor))
        headings.append(Heading(anchor=anchor, level=level, title=title))
        if marker is None:
            index += 1
        else:
            # 标记行归位到标题正下方，原本夹在中间的空行原样留在标记之后，
            # 这样下次扫描能稳定命中，正文渲染结果也不变。
            normalized.extend(lines[index + 1 : marker])
            index = marker + 1

    return "\n".join(normalized), headings


def to_json(headings: list[Heading]) -> str:
    """将大纲序列化为 headings_json。"""
    return json.dumps([{"anchor": h.anchor, "level": h.level, "title": h.title} for h in headings], ensure_ascii=False)


def from_json(raw: str) -> list[dict[str, object]]:
    """读取 headings_json；空值或损坏内容返回空列表。"""
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return value if isinstance(value, list) else []
