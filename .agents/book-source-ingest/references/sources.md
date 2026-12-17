# 古籍文史数据源接入指南

本文件是取源顺序与接入方式的唯一来源：`SKILL.md` 只引用本节，不另行维护优先级。每条记录说明接入方式、字段、字形、许可与回退路径。

---

## 0. 来源选择矩阵

先按需求定位到层，再按层选源。正文源看「正文能否干净分离」，元数据源看「字段是否结构化」，注译赏析源默认不落盘。

| 需求 | 首选 | 次选 | 不使用 |
| :--- | :--- | :--- | :--- |
| 整本书（经史子集、佛道医艺） | cn.jic.io 十藏 API（免 key、CORS 开放、按段读取） | `daizhige-org/daizhigev20` data 分支单文件；Kanseki KRX | 原库整库克隆；CTEXT 网页 |
| 诗词韵文（唐诗、宋词、诗经、楚辞、蒙学） | chinese-poetry 分卷 JSON | open-chinese 分卷 JSON（MIT，覆盖更广但出处缺失） | CTEXT（禁抓） |
| 先秦两汉经典（有 CTP API key） | CTEXT CTP API 段落接口 | cn.jic.io 儒藏/道藏文本；维基文库 | CTEXT 网页抓取 |
| 单篇篇目原文 + 逐句译文 | NiuTrans `古文原文/<书>/<章>/text.txt` | 其上游古诗文网页面（仅兜底，默认不落盘） | aopao 数据（无许可声明） |
| 校勘、异文、版本比对 | 维基文库（API 或 dump，记录修订号） | Kanseki manifest 底本信息 | — |
| 作者、朝代、著作关系等元数据 | CTEXT LOD（TTL）与 `sparql.ctext.org` | `cn.jic.io/api/people`、`/api/class` | 由正文猜作者 |
| 注释、白话译文、赏析 | 仅作校核与理解，默认不落盘 | 确需落库时走后端 `/works/import` 的 `texts` | 混入 `content` |

回退原则：来源不可达、被限流或返回鉴权错误时，记录原因并降到矩阵下一档，不绕过限制、不重试轰炸。

---

## 1. 维基文库 (Wikisource) — MediaWiki API 与官方 dump

- **接入端点**：`https://zh.wikisource.org/w/api.php`；批量场景用官方转储 `https://dumps.wikimedia.org/zhwikisource/latest/`。
- **鉴权与验证**：公开 API 无需鉴权，标准 JSON 返回。页面修订用 `action=query&prop=revisions&rvprop=ids|timestamp` 核对。
- **为什么适合 Agent**：可用 `action=query&list=search` 先定位书目与子页面树，再按卷/篇用 `action=parse` 或 `prop=revisions` 取结构化文本；社区持续校勘、修订号可追溯。
- **简体字形**：阅读页优先 `/zh-hans/` 语言变体，例如 `https://zh.wikisource.org/zh-hans/過秦論/上`；它只换字形，不代表另一种纸本版本或白话译文。
- **dump（批量通道）**：`zhwikisource-latest-pages-articles.xml.bz2` 约 12.7 GB、每月更新，另有约 13.2 GB 的 multistream 分卷版本。内容为 MediaWiki XML，需自行解析 wikitext 模板与标签；只在批量建库或全站比对时使用，单本查询仍走 API。
- **许可**：站点文本以 CC BY-SA 4.0 发布，公版古籍原文本身属公有领域；引用需署名并同协议共享，dump 使用同样受此约束。
- **版本边界**：记录页面修订号与时间。页面没有唯一底本信息时明确写「维基文库转录，未标注唯一底本」；例如《过秦论》列出《史记》《汉书》《古文观止》《古文辞类纂》等参见来源并含「一作」异文，不得擅自把某一读法说成定本。
- **正文/注释分离**：渲染文本把「一作」异文、括号夹注直接混入正文，默认只作校勘来源。若作正文，须解析 `{{另|正文|异文}}`（首参数为正文）、`{{ProperNoun|…}}`（取参数）与括号异文。
- **产出边界**：单篇篇目按作品处理，只产出通用简体原文（`content`）；译文与研析不生成文件。

---

## 2. CTEXT (中国哲学书电子化计划) — CTP API 与 LOD，不抓网页

- **接入端点**：`https://api.ctext.org/` 与官方 Python 客户端 `ctext`（PyPI）；开放数据 `https://ctext.org/tools/linked-open-data`；SPARQL 端点 `https://sparql.ctext.org/`。
- **为什么降为元数据/校勘源**：站点条款禁止自动下载，页面明确要求机构订阅，且声明识别到爬虫时会**故意返回损坏数据**。因此正文默认不取 CTEXT 网页；只有拿到 CTP API key（官网登录后在 Settings 获取）时，才按篇目结构调用段落接口。
- **正文/注释分离（有 key 时）**：段落接口返回正文段落，注释在独立 commentary 层；Plain Text 导出历史上用 `{{ }}` 标记注释边界。这是分层最干净的来源之一，但受凭证与速率限制。
- **LOD / SPARQL（元数据通道）**：Data Wiki 的人物、地点、著作、朝代、年号等实体以 TTL（RDF）格式开放下载，也可用 SPARQL 查询，适合补 `book.json` 的作者与朝代字段、以及跨书关系；它不提供可直接落盘的正文。
- **许可分层**：站点与整体内容受版权保护，不得未经许可再出版；古代原文多属公有领域；站内译文版权归原译者（版权过期者除外），引用须注明译者。CTEXT 译文不落盘。
- **失败处理**：返回 `ERR_REQUIRES_AUTHENTICATION`、403 或「Access unavailable」时停止并回退，不重试绕过。

---

## 3. NiuTrans/Classical-Modern — 文言文与现代汉语平行语料

- **仓库来源**：<https://github.com/NiuTrans/Classical-Modern>
- **数据组织**：`古文原文/` 按书籍、章节存放原文（如 `论语/学而篇/text.txt`）；`双语数据/` 按章节提供 `source.txt`、`target.txt` 与 `bitext.txt`。`statistic.md` 统计双语数据共 972,467 句对；README 报告原文 327 部、双语数据 97 部。数字是仓库版本快照，查询时以当前文件为准。
- **接入方式**：浏览 GitHub 目录或读单个 raw 文件，不克隆整库、不运行仓库里的爬取/对齐脚本。语料本身来自古诗文网抓取，仓库不再提供在线 API。
- **用途**：按书按章取原文，用句级平行译文辅助核对与理解；不是正文的第二个版本。
- **许可**：仓库代码为 MIT；MIT 只覆盖代码与文档，不自动授予其收录原文与译文的版权。逐书核对 `数据来源.txt`，来源或授权不明确时只保存书目信息与链接，不复制译文全文。
- **正文/注释分离**：`text.txt` 为纯原文，`source.txt`/`target.txt`/`bitext.txt` 为句级原文/译文/对齐，物理分区，正文无校注。
- **覆盖边界**：按书名收录，《过秦论》无独立目录（有《贾谊新书》）；此时用其上游古诗文网页面兜底，标注来源为该仓库的上游。
- **QMark 映射限制**：章节导入只有 `title` 与 `content`，不含句对齐字段。除用户明确要求，不把译文混进原文正文。

---

## 4. Kanseki Repository (漢籍リポジトリ) — 开源文本文库

- **仓库来源**：GitHub `@kanripo` 组织下的 `KR-Catalog` 及各 `KR1a`~`KR6` 目录。
- **数据组织**：按传统经史子集组织（KR1 经部、KR2 史部、KR3 子部、KR4 集部、KR5 道藏、KR6 佛藏），CC BY-SA 4.0 协议，文本规范度高。
- **为什么适合 Agent**：适合批量建库与获取权威书目元数据（书名、朝代、撰人、卷数、提要）；纯文本与 YAML frontmatter 结构清晰。
- **正文/注释分离**：KRX token `role` 显式区分 `p`（正文段落）、`n`（注释）、`q`（引文）、`h`（标题）；manifest 区分 documentary（影印/转录底本）、interpretative（整理本）、commentary（注疏）。分离最规范，但文本以繁体为主，需按字形规则处理。

---

## 5. chinese-poetry — 中华古典文集开源数据库

- **仓库来源**：`github.com/chinese-poetry/chinese-poetry`，MIT 许可（仓库 `LICENSE`）。
- **规模**：5.5 万首唐诗、26 万首宋诗、2.1 万首宋词，唐宋诗人近 1.4 万、两宋词人约 1.5 千；数据来源于互联网，采集过程无逐篇底本记录。
- **接入方式**：按目录读单个分卷 JSON（`raw.githubusercontent.com/.../master/<目录>/<文件>`），不整库克隆。

| 目录 | 文件示例 | 正文字段 | 其他字段 | 字形 |
| :--- | :--- | :--- | :--- | :--- |
| `全唐诗` | `poet.tang.0.json`（按千条分卷） | `paragraphs` | `author`、`title`、`id` | 繁体 |
| `宋词` | `ci.song.0.json` | `paragraphs` | `author`、`rhythmic` | 繁体 |
| `五代诗词/huajianji`、`五代诗词/nantang` | 分卷 JSON | `paragraphs` | `author`、`title` | 繁体 |
| `论语` | `lunyu.json` | `paragraphs` | 仅 `chapter`（无 `title`、`author`） | 简体 |
| `诗经` | `shijing.json` | **`content`** | `title`、`chapter`、`section` | 简体 |
| `楚辞` | `chuci.json` | **`content`** | `title`、`section`、`author` | 简体 |
| `四书五经` | `daxue.json` 等单书文件 | `paragraphs` | 仅 `chapter`，顶层是对象不是数组 | 繁体 |
| `元曲` | `yuanqu.json` | `paragraphs` | `dynasty`、`author`、`title` | 简体 |
| `蒙学` | `qianziwen.json` 等 | `paragraphs` | `title`、`author`、`tags` | 繁体 |
| `幽梦影`、`纳兰性德`、`御定全唐詩`、`曹操诗集`、`水墨唐诗` | 分卷或单文件 | `paragraphs` | `title`、`author` 视文件而定 | 多为繁体 |

- **正文/注释分离**：`paragraphs`（或 `content`）为正文、`notes` 为注释（README 说明括号内为原注、无括号为整理者注），字段级分离；仅适用诗词韵文，散文不适用。
- **字段不统一的处理**：读之前先取一条样本确认键名与顶层结构；`论语`/`四书五经` 缺作者与书名，需由目录名与 QMark 书目补齐；`诗经`/`楚辞` 用 `content`。
- **字形**：同库内繁简混排（上表），按 SKILL.md 的字形规则处理，不静默转换。

---

## 6. 殆知阁 / 中华古籍文库 — 超大规模古籍

三路径按优先级排列，共用同一批文本（十藏约 15,694 种、近 20 亿字）。

### 6.1 cn.jic.io API（首选，免 key）

- **入口**：`GET https://cn.jic.io/api` 返回自描述端点清单；`llms.txt` 为给 Agent 的说明。
- **端点**：`/api/find?q=<书名>` 找书取 `path`；`/api/book/<path>` 取 `bytes`、`script`、`license`、`total_chars`、`how_to_read`；`/api/text/<path>?offset=0&limit=20000` 分段读（`next_offset` 翻页，`&format=txt` 纯文本）；`/api/search?q=<句子>&canon=<藏>` 反查出处；`/api/people?q=<人名>` 取作者与作品清单；`/api/class`、`/api/poem/<id>` 取分类与诗词；另有 MCP 端点 `https://cn.jic.io/mcp`。
- **路径规则**：`canon/subfolder/title.txt`，如 `史藏/正史/史记.txt`、`儒藏/启蒙蒙学/童蒙须知.txt`；十藏为 易、儒、道、佛、子、史、诗、集、医、艺。
- **实测字段**：《史记》返回 `bytes: 1784829`、`total_chars: 600253`、`script: zh-Hans`、`license_terms` 声明公版但「未经系统校勘」；正文自带「卷一 五帝本纪第一」等卷标题，可据此切章。
- **许可**：十藏为公版古籍文本，数据源自 daizhigev20；接口声明公版可自由使用。CBETA 部分为 CC BY-NC-SA 3.0 TW（须署名、非商用、同协议），诗词部分来自 chinese-poetry（MIT）。无 key、无配额申请，允许任意来源 CORS，可缓存。

### 6.2 daizhige-org/daizhigev20（次选，含 frontmatter 与校勘）

- **接入**：`git clone --branch data --depth 1 https://github.com/daizhige-org/daizhigev20.git`（约 3 GB）；只需单本时读对应单文件 raw，不整库克隆。
- **相比原库的增量**：全文转 Markdown 并在文件头加 YAML frontmatter（含 `additional_info`、`external_links` 指向 Kanripo/CTEXT/维基文库），修正了大量繁简转换错误与论坛残留；重点典籍据维基文库或点校本重新导入、按卷拆分并保留校勘记。
- **字形**：多数为简体（继承上游不完美繁简转换），重新导入的部分改为繁体，逐文件看 frontmatter，不能整库当简体。
- **许可**：公版原文；现代人新增的标点、校记、提要的版权状态未明示，仓库无 LICENSE。只落正文，不落校记与提要。

### 6.3 garychowcmu/daizhigev20（原库，仅兜底）

- **接入**：`github.com/garychowcmu/daizhigev20`，解压后约 4.8 GB 纯 txt。
- **边界**：无统一元数据字段、无许可声明、已停止维护；只适合全文检索或正则提取书名/卷次，不直接作为 QMark 书目来源。

---

## 7. 注释、译文、赏析源（默认不落盘）

QMark 作品支持多文本版本（`texts` 为 `{label, source, content}`，≤100 版），但前端 JSON 导入只读顶层 `content`。因此这类内容当前只作校核与理解，确需落库时由用户明确要求并走后端 `POST /works/import`，`label` 取「白话译文」「注释」「赏析」。

| 来源 | 规模与字段 | 数据质量事实 | 许可 |
| :--- | :--- | :--- | :--- |
| `aopao/chinese-gushiwen` | 古文 10000 首（10 个 JSON，每千首一文件），字段 `title/dynasty/writer/type/content/remark/translation/shangxi/audioUrl`；作者 3983（`simpleIntro/detailIntro`）；名句 10000 | 字段齐全、按名篇覆盖，非全库；部分条目缺 `remark/translation/shangxi` | **无 LICENSE**，README 自述「数据皆来自网络，仅供交流学习使用」 |
| `open-chinese/poetry-collection` | 370 卷 369,597 条（`volumes/`）、按作者 13,718 文件（`by_poets/`）、AI 鉴赏 19,058 条（`appreciation/`，字段 `summary/score`） | 342,226 条 `collection_info` 为空；14 条空标题、460 条无朝代；**鉴赏数据与主数据 uuid 交集为 0，不能按 uuid 关联**；繁简混用 | MIT |

- **不落盘理由**：aopao 无许可依据，open-chinese 鉴赏无法可靠关联且为 AI 生成、评分方法未公开。两者都不得作为正文或独立版本的默认来源。
- **可用场景**：核对生僻字词、判断断句、确认篇名异写；结果写进版本预览的说明，不写进文件。

---

## 8. 许可与落盘边界

| 来源 | 许可状态 | 可落正文 | 可落元数据 | 备注 |
| :--- | :--- | :--- | :--- | :--- |
| cn.jic.io 十藏 | 公版文本，接口声明可自由使用 | 是 | 是 | 未经系统校勘，引用前核对权威底本 |
| cn.jic.io CBETA | CC BY-NC-SA 3.0 TW | 是（须署名、非商用、同协议） | 是 | 繁体，带页栏行号 |
| daizhige-org fork | 公版原文；标点/校记版权未明示 | 是（仅正文） | 是（frontmatter） | 不复制校记与提要 |
| garychowcmu 原库 | 未声明 | 谨慎（公版原文） | 否（无结构） | 已停止维护 |
| chinese-poetry | MIT（仓库许可） | 是 | 是 | 无逐篇底本记录 |
| open-chinese | MIT | 是（正文） | 是 | 出处大量缺失，鉴赏不关联 |
| aopao/chinese-gushiwen | 未声明，自述仅供交流学习 | 否 | 是（仅作者名与朝代） | 注译赏析不复制 |
| NiuTrans/Classical-Modern | 代码 MIT；文本权利另计 | 原文谨慎；译文否 | 是 | 逐书核对 `数据来源.txt` |
| 维基文库 | CC BY-SA 4.0 + 公版 | 是（署名同协议） | 是 | 记录修订号 |
| CTEXT | 站点内容受版权保护；原文多公版，译文归译者 | 仅 CTP API（有 key） | 是（LOD/SPARQL） | 禁止抓取网页 |
| Kanseki | CC BY-SA 4.0 | 是 | 是 | 以繁体为主 |

任何来源的许可不明确时，只落书目信息与来源链接，不落正文。
