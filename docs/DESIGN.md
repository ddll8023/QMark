# 个人知识库系统 — 开发设计文档

## 1. 文档定位

本文在 `v1.md` 需求描述基础上，记录当前生效的技术选型、关键设计决策与实现现状。`v1.md` 保留为需求原文，本文为当前生效的设计基线。

## 2. 已确认需求与范围

### 2.1 目标

面向个人的知识管理系统。以 Markdown 文档为知识载体，通过写入源文的稳定章节锚点组织阅读与检索。

### 2.2 范围

- **知识库管理**：单级分类（含未分类）、Markdown 文档 CRUD、外部 `.md` 导入、章节大纲解析
- **阅读体验**：源码编辑与预览切换、大纲定位与跟随、LaTeX 渲染

### 2.3 不做项

多级目录、文件系统同步、全局搜索、批量导出。

## 3. 技术栈

| 层 | 选型 |
| :--- | :--- |
| 交互层 | Vue 3 |
| 服务层 | FastAPI |
| 存储层 | SQLite |

## 4. 核心设计决策

| 决策点 | 决定 | 理由 |
| :--- | :--- | :--- |
| 章节身份（anchor） | UUID 显式标记写入 Markdown 源文：`<!-- qmark-anchor: <uuid> -->` | 标题改字、章节增删或移动均不失效，定位稳定 |
| 大纲生成 | 保存时解析「标题 + 紧邻标记」产出 `headings_json`；标记缺失时自动补生成并注入源文；导入 `.md` 走同一流程 | 与 v1.md 的降级机制自洽 |
| 删除策略 | 删分类 → 文档转未分类；删文档 → 标记进回收站；彻底删除才物理移除 | v1.md 第 7 节的保留原则；软删除避免误删丢正文 |
| 降级兜底 | 跳转时标记不存在 → 定位文档顶部并提示，不阻塞阅读 | v1.md 第 3.4 节 |
| 接口风格 | 全部 POST，以业务动作路径与 Request Schema 区分操作 | 与 Python 服务层规范一致，避免混用 HTTP 方法 |
| 主键 | SQLite 自增 Int | 原生支持，无需额外生成逻辑 |

## 5. 数据模型

主表为 `categories`、`documents`，另有历史快照表 `document_revisions`。字段定义以 v1.md 第 3 节为基础；`documents.deleted_at` 为回收站标记，非空即视为已删除。

`documents` 另有两个由正文派生的展示字段：`excerpt`（首个有效段落，截 120 字）与 `word_count`（中文按字、英文按词）。二者在新建、保存与导入时由 `modules/documents/derive.py` 计算，与 `content` 同一次写入。`/documents/list` 返回 `DocumentSummary`（含 `category_name`、`section_count`），不含正文与大纲数组；正文只经 `/documents/detail` 读取。

`document_revisions` 保存正文被覆盖前的副本，字段为标题、正文、字数与写入时间。`update_document` 仅在规范化后的正文实际变化时写入一条，每篇文档保留最近 30 份，超出后丢弃最旧；`/documents/purge` 时随文档一并删除。`/documents/revisions` 返回摘要列表，`/documents/revision` 返回可回填编辑器的正文。

## 6. 架构与数据流

- **交互层**：单视图知识库工作台（分类列表 / 文档列表 / 阅读编辑 + 大纲）
- **服务层**：分类服务、文档服务（解析大纲、注入标记）
- **依赖方向**：交互层只调服务层 API

主要数据流：

- 文档保存 → 扫描源文标题与标记 → 缺标记则生成 UUID 并注入 → 更新 `headings_json`
- 章节定位 → 取 `anchor` → 在源文定位标记 → 滚动到对应标题

## 7. 约束与待定项

- 渲染采用 markdown-it + markdown-it-texmath + KaTeX，支持 GFM 与 LaTeX
- 编辑区为 Markdown 源码，锚点标记由后端保存时按标题与标记解析，缺失则补生成注入源文
- 非阻塞假设：个人单机场景，不做并发编辑冲突处理

## 8. 开发阶段与进度

| 阶段 | 目标 | 涉及职责 | 状态 |
| :--- | :--- | :--- | :--- |
| 一 | 数据层与服务骨架：两表建表、基础 CRUD、文档标记解析 | 数据层、服务层、接口层 | 已完成，接口冒烟通过 |
| 二 | 知识库工作台与管理闭环：文档编辑 + 标记注入 + 大纲渲染；管理视图与回收站 | 交互层、文档服务 | 已完成；管理视图已于 2026-11-29 移除 |

各阶段进入时再详细讨论具体实现，本文只固定目标与依赖方向。

## 9. 第一阶段实现现状

- 后端位于 `backend/`，采用 `src` 布局与 uv 依赖管理，导入包为 `qmark`；接口统一挂在 `/api`，响应壳为 `{code, message, data}`。
- 两张表由 ORM 模型集中建表，不自动删除数据库；SQLite 路径默认 `backend/data/qmark.db`，可用 `QMARK_DB_PATH` 覆盖。
- 文档保存时扫描标题并注入锚点标记，代码块内的 `#` 行不参与大纲。
- 删除策略在 Service 内实现：删分类转未分类、删文档写回收站标记、彻底删除才物理移除。
- 已实现范围：分类/文档的 CRUD、`.md` 导入、锚点注入与保持、上述删除策略。

## 10. 第二阶段实现现状

- 前端位于 `frontend/`，Vue 3 + Vite + JavaScript；`/api` 开发期代理至 `127.0.0.1:28417`。
- 开发入口为 `scripts/start-dev.command`（macOS）与 `scripts/start-dev.cmd`（Windows），默认双启，可用 `--backend` / `--frontend` 单启；环境守卫只提示不自动安装，Ctrl+C 正常停止。端口：API 28417、Web 28418，避开常用端口。
- 交互层为三栏工作台：左栏分类与文档列表，中栏 Markdown 源码编辑/预览切换，右栏大纲；默认浅色、菜单展开，深色跟随系统。
- 样式令牌集中在 `src/styles/tokens.css`，未引入 Tailwind、Element Plus 或独立图标库；编辑/预览分段用统一 CSS 类。
- 渲染使用 markdown-it + markdown-it-texmath + KaTeX，禁用原始 HTML 与 KaTeX `trust`；预览时按大纲顺序把 anchor 写入标题 `id`。
- 请求经 `src/api/client.js` 统一解包 `{code,message,data}` 并映射错误；`useLibrary` 管理加载、保存、新建与导入状态，处理请求取消与过期响应。
- 已完成浏览器实测：新建/保存/导入文档、编辑与预览切换、大纲定位、LaTeX 渲染与系统深色主题均正常；实测前修复了 texmath 插件导入错误与预览显示锚点注释两个缺陷。

## 11. 第二阶段补充：知识库工作台完善

- 交互层为单一视图，`frontend/src/App.vue` 只渲染 `LibraryView`；顶部导航已随管理视图一并移除。
- 知识库视图抽为 `views/LibraryView.vue`，行为沿用原三栏工作台；状态迁至 `composables/useLibrary.js`，文档请求持有请求序号以隔离过期响应。切换文档、分类或导入前，若存在未保存改动先确认；⌘S 保存，脏状态在工具条可见。
- 原管理视图（分类管理、文档表格、多选批量、回收站）及其 `useAdmin`、`CategoryPanel`、`ActionMenu` 已于 2026-11-29 移除；分类的新建/改名/删除与文档改名/移动/删除在前端暂无入口。
- 服务端能力保留：`/api/categories/create|update|delete`、`/api/documents/delete|delete-batch|restore|purge` 仍在，当前无前端调用方。删除策略不变：删分类只解绑未删除文档；软删除写 `deleted_at`，`/restore` 清空，`/purge` 才物理删除，不自动清空。
- `documents` 列表仍支持 `only_uncategorized`、`deleted`、`sort_by`、`sort_dir` 参数，响应含 `deleted_at`；前端当前只按 `category_id` 查询。
- `db/session.py` 在 `create_all` 后检查 `documents.deleted_at`，缺失时补列，避免既有数据库因缺列不可用。

## 12. 列表展示（当前）

- 文档列表项展示标题、摘要（两行截断）、相对更新时间、字数与章节数；文档头展示分类、更新时间、字数与章节数。
- 左栏宽度 288px，窗口 ≤960px 时 248px；右栏大纲宽度不变。
- 既有数据库缺失 `excerpt`、`word_count` 列时由 `db/session.py` 补列；派生值在启动时由 `documents/service.py:backfill_derived` 对 `word_count = 0` 且正文非空的文档补齐，重复执行无副作用。
- 相对时间与字数格式化集中在 `frontend/src/utils/format.js`，列表与文档头共用。

## 13. 历史版本（当前）

- 服务端：`/api/documents/revisions`（摘要列表，含 `title`/`word_count`/`created_at`）、`/api/documents/revision`（单版本正文）。
- 快照只在正文实际变化时产生；读取版本正文后回填编辑器，由用户再次保存才落库，不直接覆盖现稿。
- 前端入口：工具栏「历史」按钮与右栏「大纲 / 历史」分段控件共用同一面板。面板列出相对时间、字数与版本标题，点击版本把正文载入编辑器并置为未保存态；存在未保存改动时先弹确认。已载入版本打「已载入」标记，保存后清除并重新拉取列表。
- 版本只还原正文，不还原标题：标题以现稿为准，避免载入旧版同时改错文件名。
