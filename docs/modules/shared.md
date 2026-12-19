# 公共记录

本页定位共享能力、混合职责和全局上下文。模块按需读取对应章节，不重复认领文件。源码路径相对仓库根。

## app-assembly：应用装配（全局上下文）

应用入口与路由聚合决定所有业务能力的挂载方式，修改路由前缀或异常映射时先读本节。

| 关键文件 | 全局作用 | 何时读取 |
| :--- | :--- | :--- |
| `backend/src/qmark/main.py` | 创建 FastAPI 应用、配置日志、注册异常映射与请求中间件、挂载 `/api` 聚合路由、启动时建表 | 入口行为、全局异常处理或建表时机变更时 |
| `backend/src/qmark/core/logging.py` | 日志装配：`setup_logging()` 挂 stdout 与可选文件 handler，text / json 两种格式，文件按天轮转并保留固定天数；业务模块只取 `get_logger()`，不自行加 handler | 调整日志级别、格式、落盘或保留策略时 |
| `backend/src/qmark/core/middleware.py` | 请求链路：生成并回写 `X-Request-Id`，请求结束记一条访问日志（方法、路径、状态、耗时、用户）；异常继续上抛给异常映射 | 调整请求号传递或访问日志字段时 |
| `backend/src/qmark/api/router.py` | 聚合归属各模块的路由并暴露免登录的 `/api/health` | 新增或调整模块路由挂载时 |
| `frontend/src/main.ts` | 挂载 Vue 应用，引入全局令牌与 KaTeX 样式，注册渲染异常日志 | 前端入口或全局样式装配变更时 |
| `frontend/src/App.vue` | 装配顶部栏、知识库视图（常驻）、题库及书库视图（按需挂载）、文档回收站抽屉与设置弹窗，并挂载全局模态焦点陷阱（`useFocusTrap`）；负责模块切换与离开书库时清理定位参数、跨模块跳转信号（`qbFocus` / `kbTarget`）与刷新信号 | 模块切换方式、视图常驻策略、跨模块跳转或顶层浮层挂载变更时 |

## config-and-db：配置与数据库会话（共享）

统一配置数据库连接串与请求级会话，业务模块不自行创建引擎或会话。

| 关键文件 | 共同职责 | 必要使用范围 |
| :--- | :--- | :--- |
| `backend/src/qmark/core/config.py` | 解析 `QMARK_DATABASE_URL`（必填，缺失即启动报错，不设默认值）与 `QMARK_COOKIE_SECURE`，以及 `log_*()` 日志开关（级别、格式、落盘路径、保留天数、SQL 打印） | 需要确认连接目标、环境覆盖或日志开关时 |
| `backend/src/qmark/db/base.py` | ORM 声明基类 `Base`，集中元数据 | 新增模型或建表时 |
| `backend/src/qmark/db/session.py` | 引擎、会话工厂、`init_db()` 集中建表；连接池探活，会话时区固定 UTC（仅 MySQL 执行，SQLite 无会话时区概念故跳过） | 连接参数、建表或时区行为变更时 |
| `backend/src/qmark/api/dependencies.py` | `get_db()` 每请求会话，退出时关闭；`require_user` 校验会话 Cookie | 路由需要会话或登录校验时 |
| `backend/src/qmark/modules/auth/` | 单账号口令哈希、会话签发与解析；`require_user` 的判定来源 | 登录流程、会话有效期或鉴权失败语义变更时 |

所有业务模块通过 `get_db` 获取会话；Service 持有事务边界，辅助函数不自行提交或回滚。

## response-and-errors：响应壳与异常（共享）

对外响应结构与异常映射在此集中定义，路由不重复包裹相同错误处理。

| 关键文件 | 共同职责 | 必要使用范围 |
| :--- | :--- | :--- |
| `backend/src/qmark/core/exceptions.py` | `DomainError` / `NotFoundError` / `ConflictError`、`success()` 响应壳与全局异常映射；参数校验失败与未捕获异常同样返回该壳 | 新增业务异常、调整响应结构或错误码时 |
| `frontend/src/api/client.ts` | 解包 `{code, message, data}`，把传输与业务错误映射为 `AppError`；失败时输出诊断日志并保留响应携带的 `requestId` | 新增请求端点、处理错误态或取消时 |

`code === 0` 表示业务成功；非 2xx 与 `code !== 0` 均在请求客户端转为可诊断错误。参数校验失败的 `code` 与原始错误列表、未捕获异常的 `code` 见 `core/exceptions.py`；未捕获异常的 500 响应带 `X-Request-Id`，与访问日志同值。

## frontend-infra：前端共享设施（共享）

工作台各组件共用的请求端点、状态容器与样式令牌。

| 关键文件 | 共同职责 | 必要使用范围 |
| :--- | :--- | :--- |
| `frontend/src/api/types.ts` | 后端响应模型：`Category`、`DocumentSummary`、`DocumentDetail`、`ImportResult`、`QuestionSummary`、`QuestionDetail`、`QuestionPage`、`QuestionType`、`ApiEnvelope` | 组件或状态层需要响应字段类型时 |
| `frontend/src/api/workspace.ts` | 分类列表与文档读写的 POST 端点封装，请求与响应类型取自 `api/types.ts` | 组件需要请求后端能力时 |
| `frontend/src/composables/useLibrary.ts` | 知识库视图状态：分类/文档列表、当前文档、草稿、加载与保存流程 | 知识库视图读写状态或处理请求竞态时 |
| `frontend/src/composables/useTrash.ts` | 回收站单例：顶栏计数与抽屉列表共用同一份数据，恢复/彻底删除后就地移除 | 调整回收站数据来源、计数或增删动作时 |
| `frontend/src/composables/useSettings.ts`、`frontend/src/components/SettingsDialog.vue` | 全局设置单例（主题 / 阅读字号 / 默认打开方式 / 导入跳过同名）与设置弹窗；写入 localStorage，主题落到 `html[data-theme]`，字号写到 `--reading-size` | 新增或调整设置项、主题与阅读字号来源时 |
| `frontend/src/components/TopBar.vue`、`TrashDrawer.vue` | 顶部栏（模块切换 + 个人菜单：回收站/设置/退出登录）与文档回收站抽屉；书籍和作品的回收站分别由书库内部管理 | 调整全局导航、个人菜单或回收站交互时 |
| `frontend/src/components/QmSelect.vue` | 统一下拉选择：触发器与 `.qm-input` 同高，选项列表为 listbox 浮层并 Teleport 到 body（固定定位，避开弹窗滚动裁剪），`max-height` 按触发点上下可用空间的较大值推导，两侧都不足时收缩为列表滚动；泛型 `T extends string \| number \| null`，`defineExpose({ focus })` 供弹窗打开时聚焦；`searchable` 在浮层内开过滤输入，仅作用于本次展开 | 需要单选下拉时；禁止再裸写原生 `<select>` |
| `frontend/src/components/QmTreeSelect.vue` | 层级数据下拉：居中面板承载搜索与路径底栏，触发器按路径分段显示（祖先次级色、末段主色）；`modelValue` 为锚点，`null` 表示未选、空串表示整篇 | 需要层级选项（如文档小标题）时 |
| `frontend/src/composables/useAnchoredLayer.ts` | 锚定浮层的定位与关闭：触发器测量、上下可用空间夹取、fixed 定位、外部 pointerdown 与 Esc 关闭、滚动与 resize 跟随、关闭后焦点归还；Esc 只关闭浮层栈顶层，`occupyLayer()` 供居中面板等非锚定浮层登记占位 | 新增或改造锚定浮层时；不要再各写一套定位 |
| `frontend/src/composables/useMediaQuery.ts` | 响应式媒体查询：返回 `window.matchMedia` 命中状态并在跨断点时更新；书库窄屏侧栏/章节抽屉、默认网格与大纲可用性共用 | 需要按视口断点切换布局或行为时 |
| `frontend/src/composables/useFocusTrap.ts` | 全局模态焦点陷阱：监听 `[aria-modal="true"]` 弹窗/抽屉的增删并维护模态栈，Tab / Shift+Tab 在栈顶模态内循环、焦点逃逸时拉回、关闭后归还触发元素焦点；Teleport 锚定的下拉/筛选浮层/右键菜单/轻提示/toast 不拦截；由 `App.vue` 挂载一次 | 新增或调整弹窗、抽屉与焦点归还行为时 |
| `frontend/src/components/QmButton.vue` | 统一按钮：`primary` / `secondary` / `text` / `danger` 四种语义 × `sm` 28 / `md` 34 / `lg` 44 三档，圆角与字号随档；`loading` 保留宽度并在原位显示 spinner，`iconOnly` 为方形热区且必须给 `ariaLabel`；`defineExpose({ focus })` 供父级取焦点 | 任何按钮场景；禁止再裸写原生 `<button>` 并自定义样式 |
| `frontend/src/components/QmSegmented.vue` | 分段控件：即时生效的视图/筛选切换；`mode="tabs"` 输出 `tablist`/`tab` + `aria-selected`，`mode="radio"` 输出 `radiogroup`/`radio` + `aria-checked`；roving tabindex、方向键与 Home/End（tabs 仅左右、radio 四向），`inToolbar` 切为方向键只移焦点的工具栏键位；选中指示块只过渡 `translateX`、宽度即时测量，`density` 取 regular / compact / touch，`fit="content"` 供可横滚的多项场景 | 未提交即生效的 2–4 项切换；需要先提交的表单单选改用 `QmRadioGroup` |
| `frontend/src/components/QmRadioGroup.vue` | 单选框组：待提交表单单选，`radiogroup` + `radio` + `aria-checked`，roving tabindex（已选项优先、无选中落首项）、方向键移动即选中并首尾循环；横向项间距 18px、超过 4 项强制纵向；支持 `hint`（`aria-describedby`）与整组/单项禁用 | 弹窗表单里的互斥选项（题型、位置、阅读状态等）；选项接近 7 项以上回退 `QmSelect` |
| `frontend/src/components/QmTooltip.vue` | 轻提示：替代原生 `title`，hover 延时出现、键盘聚焦立即出现；气泡 Teleport 到 body 并以 fixed 相对视口定位，避开 overflow 容器裁剪且不受 `backdrop-filter` / `filter` 祖先影响，视口滚动或缩放时自动收起；触发器自动挂 `aria-describedby` 指向气泡 id；`disabled` 期间不展示 | 图标按钮或禁用控件的补充说明；禁止再用原生 `title` |
| `frontend/src/components/QmPagination.vue` | 分页条：上/下页 + 「第 x / y 页」读数，`nav aria-label="分页"`、读数 `aria-live="polite"`、端点禁用态置灰；只带降级形态（无折叠页码组与跳页） | 窄容器列表分页（如题库左栏 288px）；需要页码定位的宽容器另补完整形态 |
| `frontend/src/composables/useConfirm.ts`、`useToast.ts` | 全局确认框与轻提示队列 | 需要不可逆操作确认或操作回执时 |
| `frontend/src/styles/tokens.css` | 全局设计令牌、深浅主题、`qm-*` 组件类与响应式断点；分段与单选组件的几何、状态与键盘逻辑在对应组件内维护，本文件只保留令牌与布局类 | 布局、配色、间距或主题变更时 |
| `frontend/src/utils/markdown.ts` | 共享 Markdown 渲染配置：`createMarkdown()` 供正文追加块行号，`renderMarkdown()` 供题目等纯展示片段；代码卡片、表格容器与围栏 SVG 图形在此统一产出，并导出列表摘要 `plainExcerpt()` 与 SVG 围栏扫描 / 归一化 | 公式、GFM、SVG、围栏代码块、表格或列表摘要规则变更时 |
| `frontend/src/utils/highlight.ts` | 代码着色：`highlightCode()` 逐行输出 `qm-line` + `tk-*`，`normalizeLang()` 归一语言别名，无外部高亮库 | 增删语言、调整着色 token 或行号结构时 |
| `frontend/src/utils/logger.ts` | 前端日志出口：统一 `[qmark]` 前缀与结构化上下文；开发期全级别输出，生产仅保留 error 与可公开的诊断字段 | 需要输出诊断日志或调整输出级别时 |

`draft` 是编辑期内存副本，切换文档或分类前需经确认才丢弃；权威数据仍在数据库。

### 浮层高度契约（弹窗 / 抽屉 / 下拉）

内容变化不得改变浮层外框尺寸，规则集中在 `tokens.css` 的 `.qm-scrim` / `.qm-dialog` / `.qm-drawer` 与 `useAnchoredLayer.measure()`：

- 弹窗按「头部 / 正文 / 操作区」三段拆分（`.qm-dialog-head` / `-body` / `-actions`），只有正文 `min-height:0; flex:1; overflow-y:auto`，头部与操作区 `flex:none`。
- 外框高度上限由视口可用高度推导，单位一律 `dvh`：Modal `min(640px, calc(100dvh - 48px))`；题目弹窗内容长且可折叠粘贴区，改用固定高度 `min(720px, calc(100dvh - 72px))`，展开与收起只改变正文滚动量。
- 浮层一律用 `margin-block:auto` 在视口内居中，空间不足时自动退化为贴顶并可滚动（居中 + `overflow` 直接叠加会把标题裁到视口外）；弹窗高度固定或受 `max-height` 约束，内容增减只改变正文滚动量。
- 校验提示行常驻占位（`.qm-dialog-msg` / `.qm-qerror`），出现与消失不推动下方按钮区。
- 外框不做 `height` 过渡；`transform: scaleY()` 伪造高度同样禁止。

## dev-scripts：开发启动脚本（全局上下文）

双平台入口统一环境守卫与退出链，缺依赖只提示不自动安装；并注入开发默认环境变量（数据库、Cookie 与日志），外部已设置则沿用。

| 关键文件 | 全局作用 | 何时读取 |
| :--- | :--- | :--- |
| `scripts/start-dev.command` | macOS 入口：守卫 uv/node/npm 与依赖目录、启动双服务、统一退出链 | 本地启动行为或平台差异变更时 |
| `scripts/start-dev.cmd` | Windows 对称入口：chcp 保存恢复、`/B` 共享控制台退出链 | Windows 启动行为变更时；当前为静态编写，未在本机执行 |

端口常量在脚本内声明，前端代理目标在 `frontend/vite.config.ts`；两者需要同步修改时一并核对。
