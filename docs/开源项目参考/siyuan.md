# SiYuan 思源笔记

返回 [开源项目参考](README.md)。本文是外部项目的参考记录，不是本项目的模块文档。

## 基本信息

| 项 | 值 |
| --- | --- |
| 仓库 | `siyuan-note/siyuan` |
| 官网 | https://b3log.org/siyuan |
| 文档 | 仓库内 `README.zh-CN.md` 与 `docs/`（含 `API.zh-CN.md`、`SY-FORMAT.zh-CN.md`） |
| 定位 | 隐私优先的个人知识管理系统，支持细粒度块级引用和 Markdown 所见即所得（README 原文） |
| 主语言（仓库统计） | TypeScript |
| 默认分支 | `master` |
| 最新 Release | `v3.8.12`（2026-11-24） |
| Star / Fork | 47451 / 3140 |
| 未关闭 Issue | 9 |
| 分发形态 | Electron 桌面（`.dmg`、`.exe`、`.AppImage`、`.deb`、`.rpm`、`.tar.gz`）、Android `.apk`、Docker 镜像；随应用分发 CLI 可执行文件 `resources/kernel/SiYuan-Kernel` |

以上数值核实于 2026-11-29，仅为快照。

仓库创建于 2020-08-30，最后推送时间为 2026-11-29。

## 许可证

根 `LICENSE` 为 GNU Affero General Public License v3.0 标准全文，未见附加条款、商业限制或对 AGPL 的修改。实际读取 `app/` 与 `kernel/` 两个一级目录，均**不存在**独立 `LICENSE` 文件，因此整仓适用根许可。

条款要点：网络服务端运行修改版时，须向使用者提供对应源码（AGPL 第 13 节）。对本地个人使用的分发不额外限制，但把代码并入分发产品会触发传染。

仓库 API 的 `license.spdx_id` 为 `AGPL-3.0`，与根 `LICENSE` 一致，无冲突。

结论：代码不可直接复制进本项目。仅可参考功能方向与产品形态，技术方案回到各依赖自身的开源文档。

README 提到「大部分功能免费，部分功能需付费会员」，属商业模式的 open-core 划分，不影响代码许可；**具体哪些能力锁在会员之后未逐项核实**。

## 技术栈

| 层 | 组成 |
| --- | --- |
| 核心引擎 `kernel/` | Go 1.26.10；SQLite 驱动用 `88250/go-sqlite3`（`mattn/go-sqlite3` 的 fork，经 `replace` 指定）；Markdown 解析走内部 Lute 引擎（`util.NewLute()`）；内容以 `.sy` 文件存放，索引落在 SQLite |
| 前端 `app/` | TypeScript + Electron；编辑器为 Vditor（`devDependencies` 中可见）；样式用 Sass + PostCSS，打包走 Webpack |
| 桌面与分发 | `electron-builder` 产物覆盖 macOS / Windows / Linux；另有 Docker 部署与 CLI 子命令（`siyuan notebook|document|block|search|export|serve` 等） |

组件与能力的对应关系：块级引用、大纲与 SQL 查询嵌入都建立在 Lute 解析出的块模型之上，不是文本层的正则匹配；因此它的「章节」是块树节点，而非本项目 `headings_json` 那种标题快照。

## 能力清单

以下按官方 `README.zh-CN.md` 的「🔮 特性」分组原样记录，未自创分类。

| 分组 | 能力 |
| --- | --- |
| 内容块 | 块级引用和双向链接、自定义属性、SQL 查询嵌入、`siyuan://` 协议 |
| 编辑器 | Block 风格、Markdown 所见即所得、列表大纲、块缩放聚焦、百万字大文档编辑、数学公式与图表流程图甘特图时序图五线谱、网页剪藏、PDF 标注双链 |
| 导出 | 块引用与嵌入块、带 assets 文件夹的标准 Markdown、PDF / Word / HTML、复制到微信公众号与知乎与语雀 |
| 数据库 | 表格视图 |
| 其他 | 闪卡间隔重复、OpenAI 接口写作与问答、Tesseract OCR、模板片段、JavaScript/CSS 代码片段、Android/iOS/鸿蒙 App、Docker 部署、API、社区集市 |

文档树管理能力从源码入口归纳（`kernel/api/filetree.go` 注册的处理函数），官方功能页未单列这一组：

| 能力 | 源码入口 |
| --- | --- |
| 新建文档、按 Markdown 新建、每日笔记 | `createDoc`、`createDocWithMd`、`createDailyNote` |
| 重命名、移动、复制 | `renameDoc`、`moveDocs` / `moveDocsByID`、`duplicateDoc` / `duplicateDocTree` |
| 删除（单篇与批量） | `removeDoc`、`removeDocByID`、`removeDocs` |
| 排序 | `setSort`、`setDocSortMode`、`changeSort`、`reorderDocs` |
| 列表与检索 | `listDocsByPath`、`searchDocs`、`getDoc`、`getHPathByID` |

## 与本项目的对照

总体结论：5 项实质重合（Markdown 文档、章节大纲、文档导入、文档管理动作、本地存储），4 项部分重合（组织维度、双向关联、复习闭环、检索与列表），对方独有的能力集中在块模型与生态一侧，共 5 类。

### 实质重合

| 本项目能力 | 对方对应 | 关键差异 |
| --- | --- | --- |
| Markdown 文档存储与渲染（`frontend/src/components/DocumentEditor.vue`） | 所见即所得编辑器 + Lute 解析 | 对方边写边解析为块树并渲染；本项目存原文，预览时才用 markdown-it + markdown-it-texmath 渲染，编辑态是纯 textarea，无块级操作 |
| 章节大纲（`backend/src/qmark/modules/documents/outline.py`） | 文档大纲 `outline` 与列表大纲 | 对方大纲来自块树的实时结构；本项目把标题解析成 `headings_json` 快照，并在源文注入 `<!-- qmark-anchor: <uuid> -->` 以固定章节身份。前者随内容实时变化，后者保证标题改字后关联不失效 |
| 单个 `.md` 文件导入（`documents/service.py:import_document`） | 导入 Markdown（`import` 子命令与 Web 端导入） | 本项目限制 2MB、要求 UTF-8、标题取一级标题或文件名，导入即注入锚点；对方走同一 Lute 解析链路，可带 assets 目录 |
| 文档管理动作（改名、移动、删除） | `renameDoc`、`moveDocs`、`removeDoc(s)` | 本项目在管理视图提供标题就地改名、移动到分类、移入回收站与批量操作；对方在文档树上直接操作，删除前另存历史副本，本项目改用 `deleted_at` 标记并在列表层过滤 |
| 本地单机存储 | SQLite + 工作区目录 | 对方 `.sy` 文件与索引库分离，支持多设备同步与数据仓库快照；本项目单文件 `backend/data/qmark.db`，无快照与恢复 |

### 部分重合

| 本项目能力 | 对方对应 | 差异 |
| --- | --- | --- |
| 单级分类（`categories` 表，无 `parent_id`） | 笔记本 + 多级文档树 | 输入都是「容器 + 文档」，但对方层级任意深、文档本身可再嵌套子文档；本项目单级且 `v1.md` 明确不做多级，两者不是同一模型 |
| 题目与文档/章节关联（`question_document_links`） | 块级引用与反向链接 | 本项目的关联是「题目 → 文档/章节」的跨实体引用，粒度到标题；对方是「块 → 块」的同层引用，粒度到段落，且双向反向链接由引擎维护。目标不同：前者为做题溯源，后者为知识编织 |
| 做题巩固（阶段三规划） | 闪卡间隔重复（`kernel/model/flashcard.go`） | 目标都是巩固记忆；输入不同——本项目是独立题目实体（题干/选项/答案/解析），对方是把已有块标记为卡片并按调度算法复习，没有「题库」这一独立数据结构 |
| 文档列表（`documents/service.py:list_documents`） | `listDocsByPath` / `searchDocs` | 本项目按 `updated_at` 倒序返回全量，无分页、无排序参数、无关键字过滤；对方支持按路径列树、按关键字检索与自定义排序 |

### 无对应

| 本项目能力 | 说明 |
| --- | --- |
| 独立题库与题型（单选/简答/概念推导） | 对方没有题目实体。闪卡只是块的一种复习标记，不承载选项与判分 |
| JSON 单题录入规范 | 对方无对应导入协议 |

### 对方独有

| 类别 | 能力 |
| --- | --- |
| 内容模型 | 块级引用、反向链接、块缩放聚焦、自定义属性、SQL 查询嵌入 |
| 数据视图 | 数据库表格视图（属性视图） |
| 学习 | 闪卡间隔重复与调度 |
| 输入输出 | PDF 标注双链、网页剪藏、OCR、导出 PDF/Word/HTML、复制到公众号/知乎/语雀 |
| 运行形态 | 多端 App（Android/iOS/鸿蒙）、Docker 部署、CLI、社区集市 |

未做「谁更好」的总体判断：两者目标不同（本项目是「文档 + 题库」的双向闭环，对方是通用知识工作空间），逐维度比较无意义。可比较的只有具体机制，已写在上表。

### 形态对比

| 维度 | 本项目 | SiYuan |
| --- | --- | --- |
| 部署 | 本地 FastAPI + Vite 开发服务，两个进程 | 本地 Go kernel + Electron 外壳，单应用；也可 Docker |
| 前端框架 | Vue 3 + 手写 CSS 令牌 | TypeScript + Electron + Vditor |
| 数据存放 | 单文件 SQLite | `.sy` 文件 + SQLite 索引 + 本地历史目录 |
| 扩展方式 | 无插件机制 | JavaScript/CSS 代码片段、社区集市 |

## 可借鉴方向

只指功能方向与产品形态，不参考其 AGPL 代码实现；具体技术方案回到本项目现有依赖。

| 方向 | 可行性 | 说明 |
| --- | --- | --- |
| 全文检索 | 中 | SQLite 自带 FTS5，可在现有库上建虚拟表；但 `v1.md` 把全局搜索列为暂缓项，引入后需要维护索引与锚点同步，本轮不做 |
| 标签（多对多） | 中 | 需新增 `tags` 与 `document_tags` 两张表及筛选界面；`v1.md` 已把题目元数据与多级组织列为暂缓，标签同属组织维度，建议等题库落地后再评估 |

软删除、分类手动排序、管理视图批量操作与多字段排序本项目已具备，不列为待借鉴方向。

不建议照搬的部分：

- **块级模型**。对方的引用、大纲、闪卡都建立在 Lute 块树上。本项目以整篇 Markdown 为存储单元，`headings_json` 与源文 UUID 标记是围绕这个前提设计的；改成块模型等于推翻数据层与关联表，收益与改动量不成比例。
- **数据仓库与云端同步**。对方为此维护了快照、密钥与多端同步链路，本项目是个人单机场景，`DESIGN.md` 第 7 节已把并发与同步排除在范围外。

## 信息来源

- 定位、特性分组、许可徽章、常见问题：https://raw.githubusercontent.com/siyuan-note/siyuan/master/README.zh-CN.md
- 根许可证：https://raw.githubusercontent.com/siyuan-note/siyuan/master/LICENSE
- 一级目录结构（确认 `app/`、`kernel/` 无独立 LICENSE）：https://api.github.com/repos/siyuan-note/siyuan/contents/
- 仓库元数据（Star、Fork、Issue、默认分支、主语言）：https://api.github.com/repos/siyuan-note/siyuan
- 最新 Release 与产物清单：https://api.github.com/repos/siyuan-note/siyuan/releases/latest
- 技术栈：https://raw.githubusercontent.com/siyuan-note/siyuan/master/kernel/go.mod、https://raw.githubusercontent.com/siyuan-note/siyuan/master/app/package.json
- 文档树管理接口：https://raw.githubusercontent.com/siyuan-note/siyuan/master/kernel/api/filetree.go
- 删除与历史备份实现：https://raw.githubusercontent.com/siyuan-note/siyuan/master/kernel/model/file.go（`RemoveDoc`、`removeDoc`）
- 闪卡模块存在性：https://api.github.com/repos/siyuan-note/siyuan/contents/kernel/model
- 本项目侧事实：`backend/src/qmark/modules/documents/outline.py`、`backend/src/qmark/modules/documents/service.py`、`backend/src/qmark/modules/categories/models.py`、`frontend/src/components/DocumentEditor.vue`、`docs/v1.md`、`docs/DESIGN.md`

未核实项：付费会员的具体功能边界；是否存在独立的回收站界面（只确认删除前写入历史目录）；UI 交互细节（未运行对方应用）。
