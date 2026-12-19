# 知识库

模块标识：`knowledge-base`。返回 [项目结构](../项目结构文档.md)。

## 职责与入口

负责知识库（分类，单层，含系统暂存箱）与其内目录树（分组节点 + 文档，层级移动与同级排序）、Markdown 文档的 CRUD 与 `.md` 导入、章节大纲的解析与定位；每篇文档必属一个知识库，无归属时落入暂存箱。删除为软删，可经轻提示撤销；回收站由顶部栏「个人」菜单进入（装配见[公共记录](shared.md)），可恢复或彻底删除。结果是一篇可编辑、可预览、带稳定章节锚点的文档。

入口为 `/api/categories/*` 与 `/api/documents/*`（后端路由分别注册于 `backend/src/qmark/modules/categories/router.py` 与 `backend/src/qmark/modules/documents/router.py`），前端为知识库两态视图（`frontend/src/views/LibraryView.vue`）：知识库列表页，以及选定知识库后的「目录栏 + 正文 + 可收起大纲」工作台。

## 关键实现与协作

### 本模块实现

| 文件 | 职责 |
| :--- | :--- |
| `backend/src/qmark/modules/categories/` | 分类模型（含 `is_system`）、请求/响应 Schema、CRUD 服务与路由；`ensure_inbox` 幂等建系统暂存箱，系统分类不可改名或删除；`list_category_stats` 为列表页聚合文档数与最近更新时间（只计非分组、未删除文档） |
| `backend/src/qmark/modules/documents/models.py` | `Document` ORM，含 `category_id`、`parent_id`、`sort_order`、`content`、`headings_json`、`deleted_at` |
| `backend/src/qmark/modules/documents/outline.py` | `normalize()` 扫描标题、注入 UUID 标记、产出大纲；`to_json()` / `from_json()` 序列化快照 |
| `backend/src/qmark/modules/documents/service.py` | 文档 CRUD、`.md` 批量导入与校验（含同分类同名跳过）、目录树父级校验（同分类/防环）、分组创建（`is_group` 强制空正文并跳过派生）、拖拽同级重排（`reorder_document` 单事务校验集合后重写 `sort_order`）、分类归属归一与移入暂存箱、空分类回填、回收站（移入/恢复/彻底删除） |
| `backend/src/qmark/modules/documents/router.py` | 文档路由，含 `/reorder`、`/delete-batch`、`/restore`、`/purge`；导入接口使用 multipart 接收多文件 |
| `frontend/src/views/LibraryView.vue` | 知识库视图：列表页与工作台两态（由 `currentCategoryId` 是否为 `null` 区分），工作台为目录栏、正文与大纲（`< 1024px` 右栏抽屉化、`< 768px` 左栏抽屉化并精简工具条）；切换文档前拦截未保存改动；落点记于 `qmark.openCategory` |
| `frontend/src/components/ConfirmDialog.vue` | 仅用于不可逆操作的确认，默认焦点在取消 |
| `frontend/src/components/ToastStack.vue` | 操作回执与撤销提示，悬停或键盘聚焦时暂停倒计时并按剩余时长续计 |
| `frontend/src/components/LibraryListView.vue` | 知识库列表页：卡片网格（名称首字标记、文档数、最近更新），暂存箱排末并标「系统」；「⋯」分发分类菜单 |
| `frontend/src/components/DocumentList.vue` | 当前知识库的目录树：单行 27px、缩进 12px、分组为分节标签（无图标、小号宽字距、右侧子项数）、文档尾区只放字数且悬停淡出让位给「⋯」（无悬停设备下「⋯」常驻可见）、选中只改底色与字重；拖拽排序（插入线 / 成为子项描边）；行尾「⋯」与右键菜单；表头为返回与新建两个图标按钮，各带提示 |
| `frontend/src/components/ContextMenu.vue` | 上下文菜单定位与关闭（由行尾「⋯」或右键触发；外部点击、Esc、外部滚动、缩放），溢出视口翻转 |
| `frontend/src/components/DocumentDialog.vue` | 文档弹窗：属性态编辑标题、分类与上级文档；移动态选目标文档与同级/子级；左下删除入口。下拉走 `QmSelect`，位置为 `QmRadioGroup` 单选 |
| `frontend/src/components/ExportDialog.vue` | 导出弹窗：仅承载「保留章节锚点」开关（每次打开回到关闭态），正文与文件名由父级传入，Esc / 遮罩 / 取消关闭 |
| `frontend/src/components/CategoryDialog.vue` | 分类弹窗：新建与重命名共用，编辑态提供删除 |
| `frontend/src/components/DocumentEditor.vue` | 基于 CodeMirror 6 承载 `live`（实时预览连续直编）与 `source`（纯源码）态，`read`（纯净阅读）态由 `markdown-it` 渲染并按大纲顺序为标题注入 `id=anchor`（代码卡片与表格容器由渲染器直出，阅读态只补标题锚点）；支持行号沟槽与空行标记、光标移入显露源码/移开渲染、`<!-- qmark-anchor: ... -->` 原子隐藏、格式化微工具条、`focus` 大纲定位与滚动章节上报 |
| `frontend/src/components/OutlinePanel.vue` | 大纲含表头（标题 + 章节数）、筛选行（28px 输入框 + 右侧 28px 批量折叠开关：未全收起时显示「收起全部」，已全收起时切换为「展开全部」；无子节或筛选期间置灰）与按层级的折叠（按锚点存 `localStorage`）；按源文实际层级递归建树，任何带子节的层级都显示三角，层级由缩进与相对层级字阶表达，单行截断；三角只切换折叠，点击标题通知父级定位到锚点 |
| `frontend/src/composables/useFileDrop.ts` | 文档区拖拽导入：同步取 `DataTransferItem` 条目后递归展开目录（跳过隐藏目录），回传文件列表供视图复用导入流程 |
| `frontend/src/utils/markdownExport.ts` | 单篇导出：`stripAnchors` 逐行剥离 `/^\s*<!--\s*qmark-anchor:\s*<uuid>\s*-->\s*$/`（跟踪 ``` / ~~~ 围栏，与 `outline.py` 同口径，围栏内不动）；`downloadMarkdown` 以 `text/markdown` Blob 触发下载，文件名由标题清洗非法字符、空标题回退「未命名文档」 |

前端状态由 `frontend/src/composables/useLibrary.ts` 承载（草稿、保存、目录树构建、层级移动与同级排序，文档请求持有序号隔离过期响应）。全局单例为确认框、轻提示、回收站与界面设置（`useConfirm.ts`、`useToast.ts`、`useTrash.ts`、`useSettings.ts`）。

Markdown 渲染使用 markdown-it + markdown-it-texmath + KaTeX，KaTeX `trust` 禁用；原始 HTML 保持 `html: false` 拦截，仅放行 `data:image/svg+xml` 链接、经 `DOMParser` 清洗的内联 `<svg>` 与整段为 `<svg>…</svg>` 的围栏代码块（直接渲染成图形，清洗或解析失败回退代码卡片）。

代码与表格由 `utils/markdown.ts` 的渲染规则直出，`utils/highlight.ts` 负责着色：`fence` 规则产出 `.qm-code-card`（语言头、`data-n` 行号、逐行 `tk-*` 着色、复制按钮），`table_open/close` 产出一层 `.qm-table-wrap`。复制事件由 `main.ts` 的全局委托接管（卡片散落在各处的 `v-html` 里，逐处绑定必漏）。着色器为内置逐行扫描，不引入高亮库与主题包：6 类语言（ts/js/py/sql/json/bash/css）按行匹配注释、字符串、数字、关键字与调用名，块注释跨行状态由 `highlightCode` 维护；语言别名在 `normalizeLang` 归一，未知语言退化为 `text` 但仍带行号。

### 跨模块与公共能力

| 来源 | 使用入口 | 协作边界 |
| :--- | :--- | :--- |
| [公共记录 · config-and-db](shared.md#config-and-db配置与数据库会话共享) | `get_db` / `Base` | 会话由请求依赖注入，模型声明依赖共享基类 |
| [公共记录 · response-and-errors](shared.md#response-and-errors响应壳与异常共享) | `success()` / `DomainError` | 路由统一响应壳，服务抛领域异常 |
| [公共记录 · frontend-infra](shared.md#frontend-infra前端共享设施共享) | `useLibrary` / `workspace.ts` | 视图状态由 Composable 持有，不自行创建请求客户端 |

## 关键链路

文档保存：编辑区草稿 → `POST /api/documents/update` → `outline.normalize()` 扫描标题，已有标记优先复用（标题与标记之间夹空行也算同一标题，扫描时把标记归位到标题正下方）、缺失锚点补 UUID 并注入源文 → 更新 `content` 与 `headings_json` → 调 `questions.sync_link_titles` 把新标题回写关联快照 → 响应返回新文档，前端 `draft` 被覆盖。

文档目录：`/documents/list` 返回 `parent_id` / `sort_order` / `child_count` / `is_group` → `useLibrary.tree` 按父级分组递归建树 → `DocumentList` 扁平化可见节点（折叠子树不产出）并渲染。移动与新建子文档经 `/documents/update` 与 `/documents/create` 的层级字段写入，后端校验同分类与防环；同级上移/下移交换两篇文档的 `sort_order`。

知识库导航：`/categories/list` 聚合返回 `doc_count` 与 `last_updated_at` → `LibraryListView` 渲染卡片 → 点击卡片记入 `qmark.openCategory` 并 `loadDocuments(id)` → 目录栏返回按钮清空范围回到列表页。

目录分组：`is_group` 为真的文档是导航容器。新建走 `/documents/create` 的 `is_group: true`（后端强制 `content` 为空、跳过摘要/字数/大纲派生），随后前端打开属性弹窗改名；点击分组只切换展开，不触发 `/documents/detail`；删除沿用软删与子节点上提。

拖拽排序：`DocumentList` 按落点算出 `{ id, parentId, orderedIds }` → `POST /documents/reorder` → `service.reorder_document()` 在一个事务内改父级、校验同级集合、按序写 `sort_order`。集合与库内不一致时返回「目录已变化，请刷新后重试」，前端保留原顺序而不做乐观更新。

章节定位：大纲点击标题 → 视图记录 `activeAnchor` 并下发 `focus{anchor,token}` → `DocumentEditor` 按当前视图换算：`read` 态 `scrollIntoView()` 到标题 `id`，`live` / `source` 态按源码标题行号经 CodeMirror `EditorView.scrollIntoView()` 定位；锚点先按标题文字匹配源码行，草稿改过标题时退回大纲序号。

大纲跟随：`read` 态滚动 → `DocumentEditor` 用 rAF 合并事件，取顶端越过参考线的最后一个 h2–h6 标题 → 上报 `visible-anchor` → 视图只更新 `activeAnchor`；当前章节若被任一层折叠遮挡，大纲先展开整条祖先链再高亮；点击大纲后的 600ms 内忽略滚动上报，避免平滑滚动经过中间章节导致高亮跳变。

编辑与阅读模式：中栏采用「画布底 + 悬浮毛玻璃胶囊工具条 + 居中纸面卡片」，`QmSegmented`（胶囊形态）切换 `实时预览（live）/ 纯源码（source）/ 纯净阅读（read）`（快捷键 `⌘E`），支持「行号」开关、「专注」模式（`⌘\`）及左右侧边栏独立动画收缩；`< 768px` 三段标签收成「预览 / 源码 / 阅读」，与目录、大纲、保存留在一行。`live` 态以 CodeMirror 6 连续直编：行号与空行 `↵` 可见、支持跨空行拖选删除、光标移入显露源码/移开渲染，且原子隐藏 `<!-- qmark-anchor: ... -->` 标记行。

`.md` 导入：`POST /api/documents/import` 一次接收多个 `files` → 逐篇校验扩展名、2MB 上限与 UTF-8 → 走同一套 `normalize()` 与入库流程，标题取文件名（去扩展名）、一级标题或占位名并裁剪到 200 字 → 正文首个一级标题与最终标题相同时删去该行及其锚点，标题只由字段承载 → `skip_existing` 由设置页的「跳过同名文件」控制（默认开），为真时同分类同名（未删除）直接跳过。响应分 `imported` / `skipped` / `failed` 三组，单篇失败不回滚已写入的文档；前端新建菜单可选多个文件或整个笔记目录（按相对路径剔除 `.obsidian`、`.git` 等隐藏目录），导入后刷新列表、选中首篇并提示汇总。

拖拽导入：`useFileDrop` 在文档区容器（`qm-docs-area`，含列表栏、正文与大纲）上监听 `dragenter` / `dragover` / `dragleave` / `drop`，拖入 `Files` 时在该区域内显示遮罩（`absolute` 覆盖容器、`pointer-events: none` 不抢落点），落下后用计数归零收遮罩；窗口层只挂 `dragover` / `drop` 拦截默认行为，容器外落下不会打开文件也不导入。条目须在事件回调内同步 `webkitGetAsEntry()` 取出，事件返回后 `items` 即被清空；目录递归读取（`readEntries` 分批，需读到空批），隐藏目录规则与目录选择器一致。取得文件后与新建菜单共用 `runImport()`：先确认未保存改动 → `importFiles()` → 汇总提示，导入目标为当前分类。

导出 Markdown：目录行尾「⋯」菜单的「导出 Markdown…」打开 `ExportDialog`（分组无此项；点非当前打开的文档先切过去再弹窗），选择是否保留章节锚点（每次打开默认关闭）→ 取编辑区 `draft`（未保存的改动一并导出，不读落库版本）→ 关闭时由 `stripAnchors` 剥离锚点行、代码围栏内不动 → `Blob` + `a[download]` 下载，文件名由标题清洗（`\ / : * ? " < > |` 与控制符替为 `-`，空标题回退「未命名文档」），成功后轻提示实际文件名。锚点是章节身份（题目关联挂在 `question_links.section_anchor` 上），只在导回 QMark 时有意义，故默认剔除；勾选保留则导回后章节身份与原有关联可恢复，重新生成锚点会让旧关联失效。

回收站（服务端；前端入口为顶部栏「个人 → 回收站」抽屉）：`POST /api/documents/delete` 或 `/delete-batch` 写 `deleted_at` 并把直接子节点上提到被删节点的父级；`/restore` 清空该字段，原分类为空或已删除时移入暂存箱；`/purge` 才物理删除。列表默认过滤 `deleted_at IS NULL`，`deleted: true` 时返回回收站内容。前端删除入口为列表项行尾「⋯」或右键菜单，删除后用轻提示的「撤销」调 `/restore`；抽屉另提供「恢复」与「彻底删除」。

暂存箱：`categories.is_system = true` 的分类，启动时由 `ensure_inbox` 幂等创建，不可重命名或删除。删分类、回收站恢复原分类失效、新建或导入未指定分类时，文档统一落入暂存箱；启动时 `backfill_inbox` 为历史 `category_id` 空值补归属，对前端而言文档始终有分类。

## 状态与关键约束

| 状态／资源 | 权威维护位置 | 生命周期与约束 |
| :--- | :--- | :--- |
| 文档原文与大纲快照 | `documents.content` / `documents.headings_json` | 入库持久化（MEDIUMTEXT）；保存时同步重算，代码块内 `#` 行不参与大纲 |
| 分类归属 | `documents.category_id` | 始终指向有效分类；删分类时其下全部文档（含回收站）移入暂存箱根层，避免遗留失效外键；恢复时失效则改投暂存箱 |
| 目录层级 | `documents.parent_id` / `sort_order` | 父级须同分类、未删除且不成环（深度上限 32）；暂存箱文档始终平铺；删除文档时直接子节点上提到其父级 |
| 分组标记 | `documents.is_group` | 为真的节点是导航容器：正文恒空、不派生摘要/字数/大纲、写入 `content` 被拒；与文档共用父级校验与上提规则 |
| 回收站标记 | `documents.deleted_at` | 非空即视为已删除；不自动清理，只有 `/purge` 才真正移除 |
| 前端编辑草稿 | `useLibrary.draft` | 临时副本；切换文档或分类前经确认才丢弃，保存失败保留输入 |
| 大纲折叠状态 | `localStorage` 的 `qmark.outline.collapsed` | 以章节锚点为键，任意层级通用，标题改字不失效；清空该键即视为全部展开 |

章节锚点是写入源文的 UUID 标记，紧贴标题下一行；标题改字与章节移动都不改变已有锚点（`MAX_ANCHOR_GAP = 5`：标题与标记间夹空行仍视为同一标题，扫描时把标记归位到标题正下方，避免编辑器回车导致重新分配）。标题被删除则锚点随之消失，关联由题库侧按失效处理；手动删除标记行同样会重新分配。
