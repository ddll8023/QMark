# QMark 导入契约与输出格式

本参考来自 `backend/src/qmark/modules/books/work_schemas.py`、`backend/src/qmark/modules/books/schemas.py` 与 `frontend/src/components/WorkDialog.vue`、`BookDialog.vue`，用于指导古籍数据落盘。

---

## 一、先判定书籍还是作品

| 类型 | 判定 | 产出文件 | 导入入口 |
| :--- | :--- | :--- | :--- |
| 作品 | 单篇独立篇目（如《过秦论》上/中/下） | `work.json`（+可选 `texts/` 镜像） | 作品 → JSON 导入 |
| 书籍 | 整本书、有卷章/目录/载体版本 | `book.json` + `chapters/*.md` | 书籍 → JSON 导入 + 阅读器拆章导入 |

不得把单篇篇目写成书籍的 `chapters/` 结构，也不得把整本书写成作品。

---

## 二、作品格式（当前默认，单通用版本）

`work.json` 顶层为数组，每项遵循 `WorkDialog` 的 JSON 解析（`parseWork`）：

| 字段 | 类型 | 限制与规则 |
| :--- | :--- | :--- |
| `title` | `string` | 1–255 字，必填；篇名保持原样 |
| `kind` | `string` | ≤64 字，可空；如「政论」 |
| `authors` | 数组 | `{ "name": "贾谊", "role": "author" }`；已有作者须带真实 `id`，不按同名推断 |
| `tags` | `string[]` | 只填来源明确出现的标签 |
| `content` | `string` | 干净简体原文，必填；不含异文、夹注、拼音、译文 |

示例：

```json
[
  {
    "title": "过秦论·上篇",
    "kind": "政论",
    "authors": [{ "name": "贾谊", "role": "author" }],
    "tags": [],
    "content": "秦孝公据崤函之固……"
  }
]
```

**关键限制**：前端 `parseWork` 只读取顶层 `content`，忽略 `texts` 等字段；写了也不会导入。`texts/` 目录可放同内容的 `.md` 镜像供阅读，不参与导入。

**后续扩展（暂不产出）**：后端 `work_schemas.Draft` 的 `texts` 是 `{label, source, content}` 数组，支持多文本版本；前端 JSON 导入不支持，需走 `POST /works/import` 或表单模式手工添加。译文、异文、研析后续可按 `label` 区分版本。

---

## 三、书籍格式

`book.json` 顶层为书目对象或数组，每项为 `BookImportItem`：

| 字段 | 类型 | 限制 |
| :--- | :--- | :--- |
| `title` | `string` | 1–255 字，必填 |
| `authors` | `BookAuthorIn[] \| string[]` | 角色 `author/editor/collator/annotator/translator`；已有作者须带真实 `id` |
| `subtitle` / `original_title` / `language` / `description` / `series` | `string` | 有长度上限，按 `schemas.py` |
| `reading_status` | 枚举 | `want_to_read / reading / read / on_hold` |
| `editions` | `BookEditionIn[]` | `format` 仅 `paper/epub/pdf/audio/other/""`；全空版本不创建 |
| `tags` / `shelf_ids` | 数组 | `shelf_ids` 只能填真实数字 ID，无法确定填 `[]` |

本地扩展字段（不进导入、不持久化）：`source`（来源、页面、底本、字形、修订号、转换说明）、`chapters` 索引（标题、正文相对路径）。

`chapters/*.md` 每章一个干净正文文件，单章 UTF-8、不超 16 MB；章节需用阅读器拆章导入，书目 JSON 不会导入正文。

---

## 四、落盘目录

```
data/<书名或篇名>/            # 用中文标题命名，不转拼音 slug
├── work.json                # 作品：单版本 content（当前默认）
├── book.json                # 书籍：书目字段 + source + chapters 索引
├── texts/                   # 可选，作品正文镜像，不参与导入
└── chapters/                # 书籍章节正文，供拆章导入
```

目录名取标题，保留中文；仅清理文件系统非法字符。来源不可达或需要回退时，在对应 JSON 的 `source` 中记录原因。

---

## 五、批量与体量边界

超出下表任一项即导入失败，制文件前先按卷/册切分。

| 项 | 上限 | 代码位置 |
| :--- | :--- | :--- |
| 单次作品 JSON 篇数 | 1–500 篇 | `WorkDialog.vue` 的 `parseWork` 批量校验 |
| 作品 JSON 文件体积 | 5 MB | `WorkDialog.vue` 的 `JSON_MAX_BYTES` |
| 单篇 `content` | 4,000,000 字符 | `work_schemas.Version.content` |
| 单篇 `texts` 版本数 | ≤100 | `work_schemas.Draft.texts` |
| 单章正文 | 16,000,000 UTF-8 字节 | `service.MAX_CHAPTER_CONTENT_BYTES` |

- 切分单位取来源自身的卷/册，不按条数硬切；一个 `work.json` 只放同一批（≤500 篇）。
- 上万篇的量级（如全唐诗）拆成多个书目录，每个目录不超过单文件限制。
- 注译赏析类内容不走前端 JSON 导入（`parseWork` 只读顶层 `content`），只能走后端 `POST /works/import` 的 `texts`。
