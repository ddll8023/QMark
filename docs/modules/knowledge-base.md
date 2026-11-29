# 知识库

模块标识：`knowledge-base`。返回 [项目结构](../项目结构文档.md)。

## 职责与入口

负责单级分类、Markdown 文档的 CRUD 与 `.md` 导入、章节大纲的解析与定位，以及文档的回收站。结果是一篇可编辑、可预览、带稳定章节锚点的文档。

入口为 `/api/categories/*` 与 `/api/documents/*`（后端路由分别注册于 `backend/src/qmark/modules/categories/router.py` 与 `backend/src/qmark/modules/documents/router.py`），前端为知识库三栏视图（`frontend/src/views/LibraryView.vue`）与管理视图（`frontend/src/views/ManageView.vue`）。

不负责题目本体与关联关系；关联的建立、筛选与删除归 [题库与关联](question-bank.md)。

## 关键实现与协作

### 本模块实现

| 文件 | 职责 |
| :--- | :--- |
| `backend/src/qmark/modules/categories/` | 分类模型、请求/响应 Schema、CRUD 服务与路由；删除分类时转未分类 |
| `backend/src/qmark/modules/documents/models.py` | `Document` ORM，含 `category_id`、`content`、`headings_json`、`deleted_at` |
| `backend/src/qmark/modules/documents/outline.py` | `normalize()` 扫描标题、注入 UUID 标记、产出大纲；`to_json()` / `from_json()` 序列化快照 |
| `backend/src/qmark/modules/documents/service.py` | 文档 CRUD、`.md` 导入与校验、分类解绑、回收站（移入/恢复/彻底删除）、关联题数统计 |
| `backend/src/qmark/modules/documents/router.py` | 文档路由，含 `/delete-batch`、`/restore`、`/purge`；导入接口使用 multipart |
| `frontend/src/views/LibraryView.vue` | 三栏知识库视图：文档选择、编辑预览、大纲与关联题目；切换文档前拦截未保存改动 |
| `frontend/src/views/ManageView.vue` | 管理视图：分类列、文档表格、筛选排序、多选批量与回收站 |
| `frontend/src/components/CategoryPanel.vue` | 管理页分类列：新建、行内重命名、上移下移、删除 |
| `frontend/src/components/ActionMenu.vue` | 行内菜单，锚定触发元素定位，点击外部或 Esc 收起 |
| `frontend/src/components/ConfirmDialog.vue` | 仅用于不可逆操作的确认，默认焦点在取消 |
| `frontend/src/components/ToastStack.vue` | 操作回执与撤销提示，含撤销按钮时悬停暂停倒计时 |
| `frontend/src/components/CategorySidebar.vue` | 知识库侧栏的分类与文档导航、新建/导入入口、侧栏折叠 |
| `frontend/src/components/DocumentEditor.vue` | 源码编辑与预览切换；渲染前剥离锚点注释，按大纲顺序给标题注入 `id=anchor` |
| `frontend/src/components/OutlinePanel.vue` | 大纲按层级缩进渲染与点击定位；一级标题即文档标题，不重复列入章节列表 |

前端状态分两处：`frontend/src/composables/useLibrary.js` 承载知识库视图（草稿、保存、关联题目，文档与题目各自持有请求序号），`frontend/src/composables/useAdmin.js` 承载管理视图（全量文档、筛选排序、多选与批量）。全局单例只有确认框与轻提示（`useConfirm.js`、`useToast.js`）。

Markdown 渲染使用 markdown-it + markdown-it-texmath + KaTeX，原始 HTML 与 KaTeX `trust` 均禁用。

### 跨模块与公共能力

| 来源 | 使用入口 | 协作边界 |
| :--- | :--- | :--- |
| [公共记录 · config-and-db](shared.md#config-and-db配置与数据库会话共享) | `get_db` / `Base` | 会话由请求依赖注入，模型声明依赖共享基类 |
| [公共记录 · response-and-errors](shared.md#response-and-errors响应壳与异常共享) | `success()` / `DomainError` | 路由统一响应壳，服务抛领域异常 |
| [公共记录 · frontend-infra](shared.md#frontend-infra前端共享设施共享) | `useLibrary` / `useAdmin` / `workspace.js` | 视图状态由 Composable 持有，不自行创建请求客户端 |
| [题库与关联](question-bank.md) | 文档删除时调用关联清理；面板按文档/章节拉题目 | 文档服务只清理关联，不删除题目本体 |

## 关键链路

文档保存：编辑区草稿 → `POST /api/documents/update` → `outline.normalize()` 扫描标题、缺失锚点补 UUID 并注入源文 → 更新 `content` 与 `headings_json` → 响应返回新文档，前端 `draft` 被覆盖。

章节定位：大纲点击 → `scrollIntoView()` 到标题 `id` → 上层记录 `activeAnchor` → 关联题目面板按该锚点可选筛选当前章节题目。

大纲跟随：预览滚动 → `DocumentEditor` 用 rAF 合并事件，取顶端越过参考线的最后一个 h2–h6 标题 → 上报 `visible-anchor` → 视图只更新 `activeAnchor`；章节筛选下停稳 350ms 后再拉题目；点击大纲后的 600ms 内忽略滚动上报，避免平滑滚动经过中间章节导致高亮跳变。

`.md` 导入：`POST /api/documents/import` → 校验扩展名与大小 → UTF-8 解码 → 走同一套 `normalize()` 与入库流程，标题取一级标题或文件名。

回收站：`POST /api/documents/delete` 或 `/delete-batch` 只写 `deleted_at`，关联记录保留；`/restore` 清空该字段，原分类已删除时落为未分类；`/purge` 才清理关联并物理删除。列表默认过滤 `deleted_at IS NULL`，`deleted: true` 时返回回收站内容。

## 状态与关键约束

| 状态／资源 | 权威维护位置 | 生命周期与约束 |
| :--- | :--- | :--- |
| 文档原文与大纲快照 | `documents.content` / `documents.headings_json` | SQLite 持久化；保存时同步重算，代码块内 `#` 行不参与大纲 |
| 分类归属 | `documents.category_id` | 删分类时仅解绑未删除的文档；回收站中文档保留原分类，便于恢复 |
| 回收站标记 | `documents.deleted_at` | 非空即视为已删除；不自动清理，只有 `/purge` 才真正移除 |
| 前端编辑草稿 | `useLibrary.draft` | 临时副本；切换文档或分类前经确认才丢弃，保存失败保留输入 |

章节锚点是写入源文的 UUID 标记，标题改字、章节增删或移动均不会改变已有锚点；标记被手动删除时关联失效，由 v1.md 定义的降级规则兜底。

文档进入回收站后，按文档/章节或分类筛选题目时不再命中该文档的关联，避免题库出现无原文可跳的题目。
