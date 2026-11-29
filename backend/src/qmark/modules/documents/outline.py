"""Markdown 标题扫描与 qmark-anchor 标记同步，产出章节大纲。"""

import json
import re
import uuid
from dataclasses import dataclass

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
ANCHOR_RE = re.compile(r"^<!--\s*qmark-anchor:\s*([0-9a-fA-F-]{36})\s*-->\s*$")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
ANCHOR_LINE = "<!-- qmark-anchor: {anchor} -->"


@dataclass(frozen=True)
class Heading:
    """单个标题的大纲条目。"""

    anchor: str
    level: int
    title: str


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
        has_marker = index + 1 < len(lines) and ANCHOR_RE.match(lines[index + 1]) is not None
        if has_marker:
            anchor = ANCHOR_RE.match(lines[index + 1]).group(1)
        if not anchor or anchor in seen:
            anchor = str(uuid.uuid4())
        seen.add(anchor)

        level = len(heading.group(1))
        title = heading.group(2).strip()
        normalized.append(line)
        normalized.append(ANCHOR_LINE.format(anchor=anchor))
        headings.append(Heading(anchor=anchor, level=level, title=title))
        index += 2 if has_marker else 1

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
