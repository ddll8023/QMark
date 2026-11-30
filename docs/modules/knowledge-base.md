# 知识库

模块标识：`knowledge-base`。返回 [项目结构](../项目结构文档.md)。

## 职责与入口

负责单级分类、Markdown 文档的 CRUD 与 `.md` 导入、章节大纲的解析与定位；删除为软删，可经轻提示撤销；回收站列表视图仍无前端入口。结果是一篇可编辑、可预览、带稳定章节锚点的文档。

入口为 `/api/categories/*` 与 `/api/documents/*`（后端路由分别注册于 `backend/src/qmark/modules/categories/router.py` 与 `backend/src/qmark/modules/documents/router.py`），前端为知识库三栏视图（`frontend/src/views/LibraryView.vue`）。

## 关键实现与协作

### 本模块实现

| 文件 | 职责 |
| :--- | :--- |
| `backend/src/qmark/modules/categories/` | 分类模型、请求/响应 Schema、CRUD 服务与路由；删除分类时转未分类 |
| `backend/src/qmark/modules/documents/models.py` | `Document` ORM，含 `category_id`、`content`、`headings_json`、`deleted_at` |
| `backend/src/qmark/modules/documents/outline.py` | `normalize()` 扫描标题、注入 UUID 标记、产出大纲；`to_json()` / `from_json()` 序列化快照 |
| `backend/src/qmark/modules/documents/service.py` | 文档 CRUD、`.md` 批量导入与校验（含同分类同名跳过）、分类解绑、回收站（移入/恢复/彻底删除） |
| `backend/src/qmark/modules/documents/router.py` | 文档路由，含 `/delete-batch`、`/restore`、`/purge`；导入接口使用 multipart 接收多文件 |
| `frontend/src/views/LibraryView.vue` | 知识库视图：分类栏、列表栏、正文与大纲四段布局；切换文档前拦截未保存改动 |
| `frontend/src/components/ConfirmDialog.vue` | 仅用于不可逆操作的确认，默认焦点在取消 |
| `frontend/src/components/ToastStack.vue` | 操作回执与撤销提示，含撤销按钮时悬停暂停倒计时 |
| `frontend/src/components/CategoryPanel.vue` | 分类栏：表头「全部文档」范围入口 + 真实分类列表（行尾「⋯」），可折叠为图标栏 |
| `frontend/src/components/DocumentList.vue` | 当前分类下的文档列表，含摘要与元信息、行尾「⋯」与右键菜单；表头「＋」展开新建与导入入口 |
| `frontend/src/components/ContextMenu.vue` | 上下文菜单定位与关闭（由行尾「⋯」或右键触发；外部点击、Esc、滚动、缩放），溢出视口翻转 |
| `frontend/src/components/DocumentDialog.vue` | 文档属性弹窗：标题与所属分类，左下删除入口 |
| `frontend/src/components/CategoryDialog.vue` | 分类弹窗：新建与重命名共用，编辑态提供删除 |
| `frontend/src/components/DocumentEditor.vue` | 源码编辑与预览切换；渲染前剥离锚点注释，按大纲顺序给标题注入 `id=anchor` |
| `frontend/src/components/OutlinePanel.vue` | 大纲按层级缩进渲染与点击定位；一级标题即文档标题，不重复列入章节列表 |

前端状态由 `frontend/src/composables/useLibrary.ts` 承载（草稿、保存，文档请求持有序号隔离过期响应）。全局单例只有确认框与轻提示（`useConfirm.ts`、`useToast.ts`）。

Markdown 渲染使用 markdown-it + markdown-it-texmath + KaTeX，原始 HTML 与 KaTeX `trust` 均禁用。

### 跨模块与公共能力

| 来源 | 使用入口 | 协作边界 |
| :--- | :--- | :--- |
| [公共记录 · config-and-db](shared.md#config-and-db配置与数据库会话共享) | `get_db` / `Base` | 会话由请求依赖注入，模型声明依赖共享基类 |
| [公共记录 · response-and-errors](shared.md#response-and-errors响应壳与异常共享) | `success()` / `DomainError` | 路由统一响应壳，服务抛领域异常 |
| [公共记录 · frontend-infra](shared.md#frontend-infra前端共享设施共享) | `useLibrary` / `workspace.ts` | 视图状态由 Composable 持有，不自行创建请求客户端 |

## 关键链路

文档保存：编辑区草稿 → `POST /api/documents/update` → `outline.normalize()` 扫描标题、缺失锚点补 UUID 并注入源文 → 更新 `content` 与 `headings_json` → 响应返回新文档，前端 `draft` 被覆盖。

章节定位：大纲点击 → `scrollIntoView()` 到标题 `id` → 上层记录 `activeAnchor` 作为当前章节高亮。

大纲跟随：预览滚动 → `DocumentEditor` 用 rAF 合并事件，取顶端越过参考线的最后一个 h2–h6 标题 → 上报 `visible-anchor` → 视图只更新 `activeAnchor`；点击大纲后的 600ms 内忽略滚动上报，避免平滑滚动经过中间章节导致高亮跳变。

`.md` 导入：`POST /api/documents/import` 一次接收多个 `files` → 逐篇校验扩展名、2MB 上限与 UTF-8 → 走同一套 `normalize()` 与入库流程，标题取一级标题、文件名或占位名并裁剪到 200 字 → 正文首个一级标题与最终标题相同时删去该行及其锚点，标题只由字段承载 → `skip_existing` 为真时同分类同名（未删除）直接跳过。响应分 `imported` / `skipped` / `failed` 三组，单篇失败不回滚已写入的文档；前端「＋」菜单可选多个文件或整个笔记目录（按相对路径剔除 `.obsidian`、`.git` 等隐藏目录），导入后刷新列表、选中首篇并提示汇总。

回收站（服务端，列表视图无前端入口）：`POST /api/documents/delete` 或 `/delete-batch` 只写 `deleted_at`；`/restore` 清空该字段，原分类已删除时落为未分类；`/purge` 才物理删除。列表默认过滤 `deleted_at IS NULL`，`deleted: true` 时返回回收站内容。前端删除入口为列表项行尾「⋯」或右键菜单，删除后用轻提示的「撤销」调 `/restore`。

## 状态与关键约束

| 状态／资源 | 权威维护位置 | 生命周期与约束 |
| :--- | :--- | :--- |
| 文档原文与大纲快照 | `documents.content` / `documents.headings_json` | SQLite 持久化；保存时同步重算，代码块内 `#` 行不参与大纲 |
| 分类归属 | `documents.category_id` | 删分类时仅解绑未删除的文档；回收站中文档保留原分类，便于恢复 |
| 回收站标记 | `documents.deleted_at` | 非空即视为已删除；不自动清理，只有 `/purge` 才真正移除 |
| 前端编辑草稿 | `useLibrary.draft` | 临时副本；切换文档或分类前经确认才丢弃，保存失败保留输入 |

章节锚点是写入源文的 UUID 标记，标题改字、章节增删或移动均不会改变已有锚点；标记被手动删除时定位失效，由 v1.md 定义的降级规则兜底。
