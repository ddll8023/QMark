# 知识库

模块标识：`knowledge-base`。返回 [项目结构](../项目结构文档.md)。

## 职责与入口

负责单级分类、Markdown 文档的 CRUD 与 `.md` 导入，以及章节大纲的解析、存储与定位。结果是一篇可编辑、可预览、带稳定章节锚点的文档。

入口为 `/api/categories/*` 与 `/api/documents/*`（后端路由分别注册于 `backend/src/qmark/modules/categories/router.py` 与 `backend/src/qmark/modules/documents/router.py`），前端为知识库工作台三栏视图（`frontend/src/App.vue`）。

不负责题目本体与关联关系；关联的建立、筛选与删除归 [题库与关联](question-bank.md)。

## 关键实现与协作

### 本模块实现

| 文件 | 职责 |
| :--- | :--- |
| `backend/src/qmark/modules/categories/` | 分类模型、请求/响应 Schema、CRUD 服务与路由；删除分类时转未分类 |
| `backend/src/qmark/modules/documents/models.py` | `Document` ORM，含 `category_id`、`content`、`headings_json` |
| `backend/src/qmark/modules/documents/outline.py` | `normalize()` 扫描标题、注入 UUID 标记、产出大纲；`to_json()` / `from_json()` 序列化快照 |
| `backend/src/qmark/modules/documents/service.py` | 文档 CRUD、`.md` 导入与大小/类型校验、分类解绑、删除时清关联 |
| `backend/src/qmark/modules/documents/router.py` | 文档路由，导入接口使用 multipart |
| `frontend/src/components/CategorySidebar.vue` | 分类与文档列表、新建/导入入口、侧栏折叠 |
| `frontend/src/components/DocumentEditor.vue` | 源码编辑与预览切换；渲染前剥离锚点注释，按大纲顺序给标题注入 `id=anchor` |
| `frontend/src/components/OutlinePanel.vue` | 大纲渲染与点击定位，回调上层更新当前章节锚点 |

Markdown 渲染使用 markdown-it + markdown-it-texmath + KaTeX，原始 HTML 与 KaTeX `trust` 均禁用。

### 跨模块与公共能力

| 来源 | 使用入口 | 协作边界 |
| :--- | :--- | :--- |
| [公共记录 · config-and-db](shared.md#config-and-db配置与数据库会话共享) | `get_db` / `Base` | 会话由请求依赖注入，模型声明依赖共享基类 |
| [公共记录 · response-and-errors](shared.md#response-and-errors响应壳与异常共享) | `success()` / `DomainError` | 路由统一响应壳，服务抛领域异常 |
| [公共记录 · frontend-infra](shared.md#frontend-infra前端共享设施共享) | `useWorkspace` / `workspace.js` | 组件读写共享状态，不自行创建请求客户端 |
| [题库与关联](question-bank.md) | 文档删除时调用关联清理；面板按文档/章节拉题目 | 文档服务只清理关联，不删除题目本体 |

## 关键链路

文档保存：编辑区草稿 → `POST /api/documents/update` → `outline.normalize()` 扫描标题、缺失锚点补 UUID 并注入源文 → 更新 `content` 与 `headings_json` → 响应返回新文档，前端 `draft` 被覆盖。

章节定位：大纲点击 → `scrollIntoView()` 到标题 `id` → 上层记录 `activeAnchor` → 关联题目面板按该锚点可选筛选当前章节题目。

`.md` 导入：`POST /api/documents/import` → 校验扩展名与大小 → UTF-8 解码 → 走同一套 `normalize()` 与入库流程，标题取一级标题或文件名。

## 状态与关键约束

| 状态／资源 | 权威维护位置 | 生命周期与约束 |
| :--- | :--- | :--- |
| 文档原文与大纲快照 | `documents.content` / `documents.headings_json` | SQLite 持久化；保存时同步重算，代码块内 `#` 行不参与大纲 |
| 分类归属 | `documents.category_id` | 删分类时置空转未分类，不删除文档 |
| 前端编辑草稿 | `useWorkspace.draft` | 临时副本；保存成功才写回，失败保留输入 |

章节锚点是写入源文的 UUID 标记，标题改字、章节增删或移动均不会改变已有锚点；标记被手动删除时关联失效，由 v1.md 定义的降级规则兜底。
