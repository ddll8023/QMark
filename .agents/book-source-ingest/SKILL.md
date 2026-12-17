---
name: book-source-ingest
description: >
  从古籍与文史类在线数据源（维基文库、CTEXT、NiuTrans/Classical-Modern、Kanseki Repository、chinese-poetry）
  查询书目或篇目并按 QMark 书库契约制成元数据文件，默认简体中文、单「通用版本」，按书名保存到项目根 data/<书名>/。
  能区分整本书（BookImportItem + chapters）与独立篇目作品（WorkDialog JSON 导入 + content）。
  当用户要求采集古籍、导入经典、生成书库元数据或整理为 QMark 兼容目录结构时使用。
compatibility: >-
  需要读取项目代码中的导入契约与路径、联网或使用网页工具查询维基文库 API、CTEXT、GitHub 仓库，
  并在项目根 data/ 目录下写入 JSON 与 Markdown 文件。不依赖特定操作系统。
---

# 古籍与文史数据源采集与 QMark 元数据制备

## 目标与边界

本技能把古籍与文史数据整理成 QMark 书库可直接使用的本地文件。原文默认简体字形，不等同于白话译文。

**先分清书籍与作品，不得混用契约**：

| 类型 | 判定 | 契约 | 产出 |
| :--- | :--- | :--- | :--- |
| 书籍 | 整本书、有目录/卷章/载体版本 | `BookImportItem` | `book.json` + `chapters/*.md` |
| 作品 | 单篇独立篇目（如《过秦论》上/中/下） | `WorkDialog` JSON 导入格式 | `work.json`（单版本 `content`）+ 可选 `texts/*.md` 镜像 |

**当前默认只产出通用版本**：每个作品只有一份通行简体原文，作为 `content`。校勘异文、夹注、拼音、白话译文、研析暂不生成文件；本技能保留其分离规则与格式说明，待后续开发启用。

### 权限与工作模式

- **只读查询与本地落盘**：仅通过 `web_search`、`fetch_content` 或公开 API 检索来源，只在项目根 `data/` 写入。
- **不执行高影响操作**：不运行数据库迁移、不调用后端导入 API、不启动服务、不运行来源仓库脚本。
- **默认简体中文**：取来源的简体字形呈现；只有繁体时需把转换方式列入版本预览并获确认，不静默转换。
- **来源优先顺序（以正文能否干净分离为首要判据）**：① CTEXT（段落正文与 commentary 分层，底本明确；无凭证或 IP 被封时不可用）；② Kanseki/KRX（token role 区分 p/n/q/h）；③ 古诗文网/NiuTrans 上游（原文/译文分区，正文无校注）；④ chinese-poetry（`paragraphs`/`notes` 分字段，仅诗词）；⑤ 维基文库（渲染文本混杂，只作校勘来源；作正文须解析 wikitext 的 `{{另|正文|异文}}`）。来源不可达时记录原因并回退。
- **不编造事实**：ISBN、出版社、出版年份、页数、评分、阅读状态、底本版本无法确认时留空或标注未确认。
- **版本预览门槛**：检索后先展示来源与具体页面、作者、底本/版本（未知就明说）、简繁字形、章节或篇目范围、修订号/日期、版权限制、脚本用途与写入路径；用户确认后才拉取与落盘。
- **脚本安全**：不运行未经审查的脚本；提取脚本的用途、输入、输出须随版本预览一并展示并获确认。

## 资源索引与按需加载

`SKILL_DIR` 是本技能目录；产出目录相对当前项目根。

| 时机 | 读取资源 |
| :--- | :--- |
| 识别数据源、API、目录结构、防爬限制 | [数据源指南](references/sources.md) |
| 核对字段、枚举、输出格式与书籍/作品差异 | [QMark 导入契约与输出格式](references/qmark-import-schema.md) |
| 新建书籍元数据 | [书籍模板](assets/book.json) |
| 新建作品元数据 | [作品模板](assets/work.json) |

## 执行流程

### 1. 判定类型并选择来源

按用户给出的书名/篇名判断是整本书还是单篇独立篇目，再对照 [sources.md](references/sources.md) 选源。篇名对应单篇文章时按作品处理，不得套用书籍的 `chapters/`。来源优先顺序见上。

### 2. 检索并展示版本预览

先检索来源目录、元数据与版本信息；此阶段不批量拉取正文、不运行脚本、不写数据文件。预览至少列明来源与页面、作者、底本或版本、文字形态、范围、修订号/时间、版权限制、脚本用途与输出路径，并说明将产出的格式（书籍或作品）。用户确认后再拉取。

### 3. 确认后拉取

- 维基文库：用 `https://zh.wikisource.org/w/api.php?action=query&prop=revisions&rvprop=content&titles=...` 或已确认页面；优先 `/zh-hans/`，记录修订号；仅作校勘时用 wikitext 模板分离异文。
- CTEXT：按已确认 URN 获取段落正文；返回 `ERR_REQUIRES_AUTHENTICATION` 或 403 时停止并回退，不绕过限制。
- 古诗文网/NiuTrans 上游：只取页面「原文」区，清除拼音夹注（如`逡（qūn）巡`）与作者链接标记；NiuTrans 仓库无独立篇目时直接用上游页面。
- Kanseki：按确认的子集与元数据格式提取。
- chinese-poetry：按确认的卷/分卷 JSON 索引读取 `paragraphs`。

### 4. 按格式落盘

在项目根按书目标题建目录 `data/<书名>/`，保留中文，不转拼音 slug；仅为文件系统非法字符做清理。

**作品（默认，单通用版本）**：`work.json` 顶层为数组，每项字段为 `title`、`kind`、`authors`、`tags`、`content`；`content` 是干净简体原文。`texts/` 可存同样正文的 `.md` 镜像供阅读，不参与导入。该格式与 `WorkDialog` 的 JSON 解析一致，可直接粘贴「作品 → JSON 导入」。

**书籍**：`book.json` 顶层为书目对象或数组，含 `BookImportItem` 字段，并附本地扩展 `source`（来源、页面、底本、字形、修订号、转换说明）与 `chapters` 索引；`chapters/*.md` 每章一个干净正文文件。扩展字段不会被书目导入持久化，章节需另行用阅读器拆章导入。

详细字段表与示例见 [qmark-import-schema.md](references/qmark-import-schema.md)。

### 5. 交付报告

说明标题、类型（书籍/作品）、来源与版本、文字形态、篇目或章节数、落盘路径，以及导入方式。来源回退时说明原因。

## 后续扩展格式（暂不产出，仅说明）

作品原生支持多文本版本，后端 `work_schemas.Draft` 的 `texts` 为 `{label, source, content}` 数组；但前端 JSON 导入的 `parseWork` 只读取顶层 `content`，会忽略 `texts` 并生成单一空标签版本。因此多版本目前只能通过后端 `POST /works/import` 或在表单模式手工「＋ 文本版本」添加。

待后续开发启用时：译文、校勘异文、研析分别作为 `label` 为「白话译文」「校勘异文」「研析」的 `texts` 版本，`source` 记录各自来源；`chapters/` 与 `book.json` 不使用 `notes/` 目录，书籍侧注释另行设计。当前任务不生成这些内容。
