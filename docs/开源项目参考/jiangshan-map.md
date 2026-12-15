# 江山时序

返回 [开源项目参考](README.md)。本文是外部项目的参考记录，不是本项目的模块文档。

## 基本信息

| 项 | 值 |
| --- | --- |
| 仓库 | `DeanChensj/jiangshan-map` |
| 官网 | https://deanchen.me/jiangshan-map/ |
| 文档 | 仓库内 `README_ZH.md`、`llms.txt`、`CONTRIBUTING_ZH.md`、`data/sources/README_ZH.md`、`data/atlas/README.md` |
| 定位 | 覆盖公元前 403 年至今的中国历史交互地图时间轴，按时间轴呈现疆域、政区、地名沿革与历史人物行迹（README_ZH 原文摘要） |
| 主语言（仓库统计） | JavaScript |
| 默认分支 | `main` |
| 最新 Release | `v1.7.0`（2026-12-13） |
| Star / Fork | 10666 / 1281 |
| 未关闭 Issue | 5 |
| 分发形态 | 纯静态网页，无运行时构建依赖；可用任意静态服务器或 Docker 运行；统计与反馈走独立 Cloudflare Worker |

以上数值核实于 2026-12-15，仅为快照。仓库创建于 2026-07-23，最后推送时间为 2026-12-15。

## 许可证

根 `LICENSE` 为 GNU General Public License v3.0 标准全文，版权方为 DeanChensj。GPL-3.0 属强著佐权许可：修改后分发时须以同一许可提供对应源码；个人本地使用不受限，把代码并入分发产品会触发传染。

`data/atlas/README.md` 声明了一项按数据层划分的例外：郡 / 州 / 府级边界（`prefectures`）源自 CHGIS V6 与 Robert M. Hartwell China Historical GIS，仅限学术与非商业用途，不得再分发，不适用 GPL-3.0；该类图层默认不随 `scripts/export_geojson.js` 导出，仅在加 `--with-prefectures` 时导出。政权轮廓（`polities`）依据同文说明源自 `aourednik/historical-basemaps`（GPL-3.0）。其余内容遵循根许可。

仓库 API 的 `license.spdx_id` 为 `GPL-3.0`，与根 `LICENSE` 一致；CHGIS 例外仅写在 `data/atlas/README.md`，未在根许可中声明，未逐目录检查是否存在其他独立 `LICENSE` 文件。

结论：代码与数据均不可直接复制进本项目。仅可参考功能方向与产品形态，技术方案回到本项目现有依赖与各依赖自身的开源文档。

## 技术栈

| 层 | 组成 |
| --- | --- |
| 前端与核心渲染 | 原生 ES6 + SVG，无运行时框架与 npm 依赖；地图、时间轴与人物纪事由 `js/app.js`、`js/atlas_person.js`、`js/atlas_search.js`、`js/atlas_api.js` 等脚本直接驱动 |
| 数据与构建 | 数据以 JS 常量（`js/lore_core.js`、`js/lore_detail.js`、`js/map_data.js`）、JSON（`data/sources/`、`data/topics/`）与 GeoJSON（`data/atlas/`）保存；Node 零依赖脚本生成 `atlas_snapshots.js`、`atlas_boot.js`、`milestone_sources.js` 与 `topics/*.html` |
| 校验与检索索引 | Node 零依赖审计脚本（`scripts/audit_sources.js`、`audit_persons.js`、`audit_topics.js`、`validate_atlas.js` 等）；史事拼音索引由 `scripts/search-pinyin/` 内固定版本的 `pinyin-pro` 隔离构建为 `js/event_pinyin.js` |
| 服务与接入 | 静态托管或 Dockerfile；`workers/feedback`、`workers/stats` 为 Cloudflare Worker；`scripts/mcp_server.js` 提供本地 Stdio MCP；`skills/jiangshan-atlas/` 提供 Agent Skill 与 Python 脚本（查询、截图） |

组件与能力的对应关系：地图与时间轴直接操作 SVG 与 GeoJSON 快照，无地图框架；人物纪事不是独立后端接口，所有事件聚合在浏览器内由 `js/atlas_person.js` 从多份静态数据计算；静态专题图志由 `scripts/build_seo_topics.js` 离线生成，不是运行时路由。

## 能力清单

以下按官方 `README_ZH.md` 的「核心玩法」分组原样记录，接入能力据 `llms.txt` 与 `SKILL.md` 补充。

| 分组 | 能力 |
| --- | --- |
| 时间轴与疆域 | 18 个历史时期、200+ 幅疆域与政区快照、同屏多政权、上一阶段虚线残影、帝王年号与大事出处、州府悬停与今省对照、水系古泽与古海岸线、时间轴缩放、只看版图、语音讲解 |
| 点地溯源 | 古今政区沿革卡片、名城题记、定点地标大事、天下名关与诗词名胜、按「史事纪要」筛选朝代并跳转年份 |
| 点人溯事、多人同看与事件沙盘 | 人物行迹与国器流转、多人同世交集与同途相逢、8 场双阵营事件沙盘逐站推演进 |
| 舆图小试 | 舆图寻址（古地名落针）与看图断代两套 5 题制挑战、封号与战绩海报 |
| 延伸阅读 | 静态历史专题图志：朝代、事件沙盘、行迹、特色专题、人物 / 国器、地点、索引页 |
| 接入与检索 | 全局搜索与拼音匹配、URL 深链（`year/place/person/event/polity/hover/lang` 等）、`window.atlasAPI`、WebMCP、本地 Stdio MCP、Agent Skill |

数据与出处治理不在玩法分组内，据 `CONTRIBUTING_ZH.md` 与 `data/sources/README_ZH.md` 归纳：

| 能力 | 机制 |
| --- | --- |
| 人物与事件档案 | `PERSON_PROFILES` 与按需加载的 `PERSON_DETAILS` 按 `key` 合并；人物、事件沙盘、国器共用一张表，以 `isStory` / `isRelic` 区分 |
| 事件存储 | 编年大事在 `DYNASTY_DATA[].milestones`；定点事件在 `PLACE_LANDMARK_EVENTS`，固定 `id` 形如 `<朝代>:<年份>`，同年重复追加字母 `b`、`c` |
| 人物事件聚合 | `atlas_person.js:_collectPersonEvents()` 运行时合并策展站点（J）、他人行迹关联（J_CO）、编年大事（M）与地标事件（L），按年份与距离阈值去重 |
| 多人对照 | 最多 4 人；相遇判定 `|Δyear| <= 3` 且距离 `<= 45km`（同名核心地名 `< 85km`）；同世共处年数条；人物页共现关系按同事件或同年 35km 内两两统计，每人最多 8 个 |
| 出处 | `data/sources/works.json` 登记书目（`primary` / `secondary` / `dataset` / `web`）；引用记录仅 `{w, loc?, url?, note?}`，按稳定记录键 `milestone:` / `event:` / `journey:` / `person:` 挂载；`baseline.json` 基线只减不增，新增记录无出处时 CI 失败 |
| 数据审计 | `audit_sources.js --check`、`audit_persons.js`、`audit_topics.js`、`validate_atlas.js` 等脚本校验格式、引用目标、生成物一致性与专题结构 |
| 静态专题生成 | `build_seo_topics.js` 从同一批数据生成 `topics/<朝代>.html`、`story-<key>.html`、`journey-<key>.html`、`person-<key>.html` 等页面，并同步 `sitemap.xml` 与首页 |

## 与本项目的对照

总体结论：0 项实质重合，4 项部分重合，QMark 独有的能力集中在编辑、数据库持久化与回收站一侧，对方独有能力集中在时空数据、人物事件叙事、出处考据与静态专题一侧。最接近的「人物档案」只算部分重合：QMark 的 `authors` 是书目责任者实体，对方的人物条目是历史图志的叙事索引，核心目标不同。

### 实质重合

按「输入、输出、核心目标」三项全同的判准，没有实质重合项。以下部分重合项列出最接近的对应能力与差异。

### 部分重合

| 本项目能力 | 对方对应 | 差异 |
| --- | --- | --- |
| 书库人物（作者）档案：`authors` 表存 `name`、`sort_name`、`aliases`、`lifespan`、`bio`，经 `book_authors` / `work_authors` 带角色与顺序关联书目和作品；支持姓名 / 别名检索、改名重算排序键、有关联时禁止删除（`backend/src/qmark/modules/books/author_service.py`） | `PERSON_PROFILES` / `PERSON_DETAILS`：`key`、`zh/en`、`courtesy`、`dynastyKey`、数值 `span` 与 `spanUnknown`、`aliases`、`tokens`、`journeyKey`、`evCount`，按 `key` 合并详情 | QMark 是数据库实体，有 CRUD 界面与引用约束，身份服务于书目署名；对方是 Git 内静态数据，无编辑界面，身份服务于时间轴与行迹聚合，并把事件沙盘与国器也塞进同一张表 |
| 专题组织：`book_shelves` 多级专题树，`books_shelves` / `work_shelves` 多对多归属，另有 `book_tags` 标签 | `data/topics/featured_topics.json` 静态专题配置：`slug`、`titleZh`、`summaryZh`、`keywords`、`inspectQuery`、`mapQuery`、`dynastyKeys`、`relatedSlugs`；专题互链在构建时按朝代、年份区间、35km 距离与文本提及生成 | QMark 由用户维护层级与归属并参与筛选；对方专题是人工编写的只读配置，关系由脚本推导，不存在用户管理语义 |
| 长文阅读：共享 Markdown 渲染器，知识库实时预览 / 纯源码 / 纯净阅读三态，书库章节与作品按章读取（`frontend/src/components/DocumentEditor.vue`、`docs/books-design.md`） | 静态专题页 `topics/*.html`、人物纪事卡片与行迹时间轴 | QMark 存可编辑 Markdown 并维护章节锚点；对方页面由结构化数据离线生成，只读且以年份、站点、引文为骨架，不含整本书的目录管理 |
| URL 状态恢复：`?module=books&catalog=works&entry=<id>` 等参数恢复模块、范围、书目、目录与条目 | 深链 `?year=&place=&person=&event=&polity=`，支持多站点路线与多人对照，并由 `window.atlasAPI.inspect()` 返回结构化上下文 | QMark 参数只恢复界面选择；对方参数是领域查询入口，会在前端解析地名、坐标、年份与人物并驱动地图镜头、轨迹和卡片 |

### 无对应

| 本项目能力 | 说明 |
| --- | --- |
| Markdown 编辑与章节锚点 | 对方无在线编辑功能，地图与专题数据均为仓库内静态文件，靠 Git 与脚本维护 |
| 书籍、作品、文本版本与目录管理（`books`、`works`、`work_texts`、`book_chapters`、`book_editions`） | 对方的专题页由同一批数据生成，不存在书目 / 版本 / 章节的独立实体 |
| 软删除、回收站、作品引用保护 | 对方没有删除与恢复语义 |
| 题库练习与题目关联 | 对方只有地理历史测验（舆图寻址、看图断代），不涉及题目库与文档小节关联 |
| 登录鉴权与数据库持久化 | 对方为公开静态站点，无账号、无服务端数据库 |
| 拆章导入、书单 / 作品 JSON 导入 | 对方无批量导入入口，数据通过 PR 提交 |

### 对方独有

| 类别 | 能力 |
| --- | --- |
| 时空地理 | 交互地图、历代疆域与政区快照、古今地名沿革、名关、水系与古海岸线 |
| 人物叙事 | 人物行迹、国器流转、多人同看、相遇匹配、同世交集、人物共现关系 |
| 事件管理 | 编年大事、定点地标事件、双阵营事件沙盘（阵营、有序站点、合围箭头、引文） |
| 考据与出处 | 书目登记、按稳定记录键挂载的引用、基线棘轮、出处页面自查脚本 |
| 检索与接入 | 全局搜索与拼音索引、深链、JS API、WebMCP、本地 MCP、Agent Skill |
| 专题与测验 | 静态专题图志生成、舆图小试 |

逐维度判断（含证据类型）：

- **人物档案的编辑与维护**：QMark 具备（已确认事实：`author_service.py` 的 `save_author` / `delete_author`、`author_router.py` 接口）；对方无编辑入口（已确认事实：仓库内无管理界面，数据为 JS 常量）。设计推断：个人维护成本 QMark 更低，但对方的人物字段更贴合历史叙事（数值 `span` 与 `spanUnknown` 区分生卒未知端、`tokens` 与 `journeyKey` 直接服务聚合）。
- **人物与事件的关联**：对方深度更高（已确认事实：`_collectPersonEvents()` 合并五类来源并按优先级去重）；其识别主要依赖 `tokens` 文本匹配与硬编码排除项（已确认事实：`js/atlas_person.js` 中的排除规则与 `audit_persons.js` 的姓氏正则）。设计推断：这种匹配方式在文本改字、同名人物或背景提及时存在误归风险，QMark 若做事件关联应走显式外键或关联表。
- **出处与考据**：对方有完整链路（已确认事实：`audit_sources.js` 的键校验、`baseline.json` 棘轮、`check_sources.js` 核对卷次与纪年）；QMark 无对应能力。未量化对比：对方未提供出处覆盖率数字，本记录不给出「覆盖多少」的判断。
- **人物数据组织**：对方把事件沙盘与国器放入人物表（已确认事实：`js/lore_core.js` 中 `anshi` 带 `isStory`、`yuxi` 带 `isRelic`）；QMark 的作者表职责单一。设计推断：QMark 不应照搬这种混表方式。

### 形态对比

| 维度 | 本项目 | 江山时序 |
| --- | --- | --- |
| 部署 | 本地 FastAPI + Vite 开发服务；线上前端静态资源 + Python 后端 | 纯静态站点，任意静态服务器或 Docker |
| 前端框架 | Vue 3 + TypeScript + 手写 CSS 令牌 | 原生 ES6 + SVG，无框架 |
| 数据存放 | MySQL 5.7 / 本地 SQLite，Alembic 迁移 | 仓库内 JS / JSON / GeoJSON 源文件与生成物 |
| 更新方式 | 应用内编辑，接口写入数据库 | 修改源文件 + Node 脚本构建 + CI 校验 |
| 检索 | 题库题干、作者姓名 / 别名等模块内检索 | 全局搜索，含别名与拼音索引 |

## 可借鉴方向

只指功能方向与产品形态，不参考其 GPL-3.0 代码与 CHGIS 边界数据；具体技术方案回到 QMark 现有 FastAPI + SQLAlchemy + MySQL/SQLite 栈。

| 方向 | 可行性 | 说明 |
| --- | --- | --- |
| 人物、事件、出处三分离 | 中 | 人物表保留身份与生卒 / 别名；事件独立成表并显式关联人物；出处单独挂到书目与记录键。需新增表、Alembic 迁移、API 与录入界面，但不新增外部依赖 |
| 出处记录结构与来源登记 | 中 | `works` 书目表区分史籍 / 今人著作 / 数据库 / 网页，引用记录只存书名键、卷次或篇名、可选链接与校记；新增记录要求出处、存量用白名单逐步补齐。依赖现有数据库与表单，工作量为录入与展示 |
| 章节到人物 / 事件单向软链接 | 高 | 复用 `book_chapter_links` 的已有模式：链接记在章节或小节锚点上，失效置灰、不阻断任何一端删除；只需扩展目标类型或新增关联表与选择面板 |
| 人物年谱由显式关联聚合 | 低 | 需要事件实体、按时间排序的聚合服务与年谱展示，属独立产品设计；可参考对方「不在人物表重复存事件文本」的思路，但关联应使用显式外键而非文本匹配 |
| 人物共现关系 | 中 | 同一事件多人物两两共现、按次数排序并限量，用关系查询或聚合服务即可；不新增外部组件 |
| 稳定外部键 | 高 | 为人物、事件、出处保留导入导出不变的稳定键（类似章节锚点与对方事件 `id` 一经提交不改），改名不破链；现有整型主键外加一列外部键即可 |

不建议照搬的部分：

- **静态文件 + Git 维护模式**。QMark 是单账号数据库应用，有应用内编辑、软删除与迁移治理；把史料改为 JS 常量加脚本构建会放弃这些既有能力。
- **把事件、国器塞进人物表**。`isStory` / `isRelic` 分支让 `PERSON_PROFILES` 同时承担三种实体，QMark 应分表表达。
- **用 `tokens` 文本匹配与硬编码排除项识别参与人物**。这是对方在静态无外键条件下的折中；QMark 有数据库，应使用显式关联。
- **地图与 CHGIS 边界层**。范围不匹配，且郡州府边界受非商业、不可再分发条款约束。

## 信息来源

- 定位、核心玩法、许可说明：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/README_ZH.md
- 机器可读能力与深链协议：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/llms.txt
- 贡献规范、目录结构、事件沙盘配置步骤、人物收录标准：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/CONTRIBUTING_ZH.md
- 根许可证：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/LICENSE
- 边界数据许可例外：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/data/atlas/README.md
- 仓库元数据（Star、Fork、Issue、默认分支、主语言、创建 / 推送时间、API license 字段）：https://api.github.com/repos/DeanChensj/jiangshan-map，核实于 2026-12-15
- 最新 Release：https://api.github.com/repos/DeanChensj/jiangshan-map/releases?per_page=5，核实于 2026-12-15
- 出处格式与规则：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/data/sources/README_ZH.md
- 书目登记：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/data/sources/works.json
- 人物引用示例：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/data/sources/persons.json
- 行迹引用示例：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/data/sources/journeys.json
- 人物档案字段与 `isStory` / `isRelic` 条目：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/js/lore_core.js
- 地标事件字段：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/js/lore_detail.js
- 人物事件聚合、多人相遇判定、对比推荐：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/js/atlas_person.js
- 人物候选审计规则：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/scripts/audit_persons.js
- 出处审计与基线棘轮：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/scripts/audit_sources.js
- 静态专题生成与共现关系：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/scripts/build_seo_topics.js
- 专题结构审计：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/scripts/audit_topics.js
- 特色专题配置：https://raw.githubusercontent.com/DeanChensj/jiangshan-map/main/data/topics/featured_topics.json
- 本项目侧事实：`docs/books-design.md`、`docs/DESIGN.md`、`docs/modules/knowledge-base.md`、`docs/modules/question-bank.md`、`backend/src/qmark/modules/books/models.py`、`backend/src/qmark/modules/books/author_service.py`、`docs/开源项目参考/README.md`

未核实项：未运行对方站点，界面交互细节仅依据 README、贡献指南与源码；未逐一核对人物、行迹、专题的精确条目数（约 200 条人物档案来自 `CONTRIBUTING_ZH.md` 口径）；未逐目录检查是否存在根 `LICENSE` 与 `data/atlas/README.md` 之外的其他许可声明。
