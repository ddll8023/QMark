---
name: book-source-ingest
description: >
  从古籍与文史类在线数据源（中华古籍文库 cn.jic.io / 殆知阁、chinese-poetry、NiuTrans/Classical-Modern、
  维基文库、CTEXT、Kanseki Repository）查询书目或篇目并按 QMark 书库契约制成元数据文件，
  默认简体中文、单「通用版本」，按书名保存到项目根 data/<书名>/。
  正文源与注译赏析源分列：注释、译文、赏析只作校核与参考，不写入正文。
  能区分整本书（BookImportItem + chapters）与独立篇目作品（WorkDialog JSON 导入 + content）。
  当用户要求采集古籍、导入经典、生成书库元数据或整理为 QMark 兼容目录结构时使用。
compatibility: >-
  需要读取项目代码中的导入契约与路径，联网访问公开 API（维基文库 MediaWiki、cn.jic.io、CTEXT LOD）
  或 GitHub raw 文件，并在项目根 data/ 目录下写入 JSON 与 Markdown 文件。不依赖特定操作系统。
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

### 来源分层与落盘权限

| 层 | 用途 | 可落盘内容 | 典型来源 |
| :--- | :--- | :--- | :--- |
| 正文源 | 提供 `content` 与 `chapters/*.md` 的干净原文 | 公版原文正文 | cn.jic.io 十藏、chinese-poetry、NiuTrans `古文原文/`、维基文库、Kanseki、CTEXT CTP API（有 key） |
| 元数据源 | 书目、作者、朝代、卷次、分类 | 只填 `book.json` / `work.json` 的元字段 | `cn.jic.io/api/book`、`/api/people`、CTEXT LOD/SPARQL、维基文库页面信息 |
| 注译赏析源 | 注释、白话译文、赏析、AI 鉴赏 | **默认不落盘**，只作校核；确需落库须用户明确要求并走后端 `POST /works/import` 的 `texts` | aopao/chinese-gushiwen、open-chinese/poetry-collection、CTEXT 译文 |

注译赏析来源多未声明许可或版权归译者（见 [sources.md §8](references/sources.md)），不得混入 `content`。

### 权限与工作模式

- **只读查询与本地落盘**：仅通过 `web_search`、`fetch_content` 或公开 API 检索来源，只在项目根 `data/` 写入。
- **不执行高影响操作**：不运行数据库迁移、不调用后端导入 API、不启动服务、不运行来源仓库脚本。
- **默认简体中文**：取来源的简体字形呈现；只有繁体时需把转换方式列入版本预览并获确认，不静默转换。
- **取源顺序**：见 [sources.md §0 来源选择矩阵](references/sources.md)，本节不重复维护。两条硬规则：① CTEXT 只走 CTP API 与 LOD/SPARQL，不抓取网页——站点禁止自动下载，识别爬虫时会返回故意损坏的数据；② 整本书优先用 cn.jic.io 分段 API，不用整库克隆。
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

按用户给出的书名/篇名判断是整本书还是单篇独立篇目，再对照 [sources.md §0](references/sources.md) 的来源选择矩阵选源。篇名对应单篇文章时按作品处理，不得套用书籍的 `chapters/`。

### 2. 检索并展示版本预览

先检索来源目录、元数据与版本信息；此阶段不批量拉取正文、不运行脚本、不写数据文件。预览至少列明来源与页面、作者、底本或版本、文字形态、范围、修订号/时间、版权限制、脚本用途与输出路径，并说明将产出的格式（书籍或作品）。用户确认后再拉取。

### 3. 确认后拉取

按来源类型执行，只用已确认的书目/篇目，不批量扫库：

- **整本书（经史子集、佛道医艺）**：`GET https://cn.jic.io/api/find?q=<书名>` 取 `path` → `GET /api/book/<path>` 核对 `bytes`、`script`、`license`、`total_chars` → `GET /api/text/<path>?offset=0&limit=20000` 按 `next_offset` 逐段拼接（`&format=txt` 取纯文本）。按正文中的「卷X」标题行切章；无卷结构时按 `bytes` 判断是否拆分。API 未收录时改读 `daizhige-org/daizhigev20` data 分支的单个文件，不整库克隆。
- **诗词韵文**：按 [sources.md §5](references/sources.md) 的目录与字段表读取。字段不统一：`诗经`/`楚辞` 用 `content`，`论语`/`四书五经` 只有 `chapter`，其余多为 `paragraphs`；`全唐诗`/`宋词`/`四书五经`/`蒙学` 为繁体。读前先取一条样本确认键名与顶层结构。
- **平行语料与单章原文**：读 NiuTrans `古文原文/<书>/<章>/text.txt`；仓库无独立篇目时才用其上游古诗文网页面兜底，只取「原文」区，清除拼音夹注（如`逡（qūn）巡`）与作者链接标记，且默认不落盘。
- **校勘与异文**：维基文库 API（`action=query&prop=revisions&rvprop=content`，优先 `/zh-hans/`，记录修订号），按需解析 `{{另|正文|异文}}` 等 wikitext 模板；批量场景用官方 dump。
- **元数据与知识图谱**：CTEXT LOD（TTL）与 `sparql.ctext.org` 取作者、朝代、著作关系；`cn.jic.io/api/people?q=<人名>` 取作者与作品清单。
- **Kanseki**：按确认的子集与 KRX token role 提取。

### 4. 按格式落盘

在项目根按书目标题建目录 `data/<书名>/`，保留中文，不转拼音 slug；仅为文件系统非法字符做清理。

**作品（默认，单通用版本）**：`work.json` 顶层为数组，每项字段为 `title`、`kind`、`authors`、`tags`、`content`；`content` 是干净简体原文。`texts/` 可存同样正文的 `.md` 镜像供阅读，不参与导入。该格式与 `WorkDialog` 的 JSON 解析一致，可直接粘贴「作品 → JSON 导入」。

**书籍**：`book.json` 顶层为书目对象或数组，含 `BookImportItem` 字段，并附本地扩展 `source`（来源、页面、底本、字形、修订号、转换说明）与 `chapters` 索引；`chapters/*.md` 每章一个干净正文文件。扩展字段不会被书目导入持久化，章节需另行用阅读器拆章导入。

**导入体量边界（超出即失败，须先切分）**：

| 项 | 上限 | 依据 |
| :--- | :--- | :--- |
| 单次作品 JSON | ≤500 篇且文件 ≤5 MB | `WorkDialog.vue` 的 `JSON_MAX_BYTES` 与 1–500 篇校验 |
| 单篇 `content` | ≤4,000,000 字符 | `work_schemas.Version.content` |
| 单章正文 | ≤16,000,000 UTF-8 字节 | `service.MAX_CHAPTER_CONTENT_BYTES` |

按卷/册切分文件，一个 `work.json` 只放同一批次（≤500 篇）；唐宋诗集这类上万篇的量级按卷分多个目录，不合并成单文件。

详细字段表与示例见 [qmark-import-schema.md](references/qmark-import-schema.md)。

### 5. 交付报告

说明标题、类型（书籍/作品）、来源与版本、文字形态、篇目或章节数、落盘路径，以及导入方式。来源回退时说明原因。

## 后续扩展格式（暂不产出，仅说明）

作品原生支持多文本版本，后端 `work_schemas.Draft` 的 `texts` 为 `{label, source, content}` 数组；但前端 JSON 导入的 `parseWork` 只读取顶层 `content`，会忽略 `texts` 并生成单一空标签版本。因此多版本目前只能通过后端 `POST /works/import` 或在表单模式手工「＋ 文本版本」添加。

注译赏析的可用来源已经存在（aopao/chinese-gushiwen 有 `remark`/`translation`/`shangxi`，open-chinese 有 AI 鉴赏），但前者无许可声明、后者的鉴赏数据与主数据无法按 uuid 关联，故当前只作校核。启用时分别作为 `label` 为「白话译文」「校勘异文」「研析」的 `texts` 版本，`source` 记录各自来源，且只能走后端 `POST /works/import`（`texts` ≤100 版、单版 `content` ≤4,000,000 字符）；`chapters/` 与 `book.json` 不使用 `notes/` 目录，书籍侧注释另行设计。当前任务不生成这些内容。
