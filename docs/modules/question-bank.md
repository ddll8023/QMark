# 题库

模块标识：`questions`。返回 [项目结构](../项目结构文档.md)。

## 职责与入口

负责题目的录入、筛选、作答与「题目 ↔ 文档小标题」的双向关联。题目自带知识库归属（`category_id`），与它关联的文档分类相互独立——一题可挂多篇文档的多个小节，归属必须自己能成立。

入口为 `/api/questions/*`（后端注册于 `backend/src/qmark/modules/questions/router.py`），前端为题库视图（`frontend/src/views/QuestionBankView.vue`，工具条 + 左列题目列表 / 右列作答区）与知识库右栏的「题目」页签（`frontend/src/components/QuestionPanel.vue`）。

本期不含复习调度：没有到期队列、评级与复习日志。浏览式练习是「按当前筛选结果与序号升降逐题作，答完即弃」；「出题」在弹窗内选知识库 / 文档范围后抽一轮（可限量、可按重要性加权）作答，交卷即弃，两者都不落库；出题弹窗另支持把按当前设置新抽的一套导出为 PDF / Word（可选附带答案与解析）。

## 关键实现与协作

### 本模块实现

| 文件 | 职责 |
| :--- | :--- |
| `backend/src/qmark/modules/questions/models.py` | `Question`（题型、题干、选项 JSON、答案、解析、`category_id`、`importance`、`archived_at`）与 `QuestionLink`（题目、文档、`section_anchor`、`section_title` 快照）；唯一键 `(question_id, document_id, section_anchor)`，`section_anchor` 空串表示只关联整篇 |
| `backend/src/qmark/modules/questions/schemas.py` | 请求与响应模型；列表请求带 `page` / `page_size`，列表响应为 `QuestionPage`（`items` / `total` / `page` / `page_size`），不含答案与解析 |
| `backend/src/qmark/modules/questions/service.py` | 题目 CRUD、关联校验与全量替换、三级筛选与分页取页（`_list_conditions` 收条件、count 与取页同源）、按序号升 / 降序取页、按筛选抽一轮题（`build_quiz` + `_weighted_sample`：Python 侧按权重不放回，`seed` 固定整轮）、重要性增减（`bump_importance`）、归档批量清理（`purge_archived`）、知识库删除时迁题、文档彻底删除时解绑、归档重算（`refresh_archive_for_*`） |
| `backend/src/qmark/modules/questions/router.py` | `/list`、`/detail`、`/create`、`/update`、`/importance`、`/quiz`、`/delete`、`/purge-archived`，全部 POST；JSON 录入由前端解析后走 `/create`，无独立端点 |
| `frontend/src/views/QuestionBankView.vue` | 题库页（`< 768px` 转为列表与作答两段式切换，工具条压成单行：筛选触发器只留图标、题干搜索折叠为开关、题量隐藏、题型分段可内部横滚）：顶部工具条横跨两列，左起筛选触发器（打开锚定 Popover 承载知识库 / 文档 / 小标题三级下拉，触发器带生效条件计数）、题型 `QmSegmented`、题干搜索，右端题量；排序入口在左栏表头（桌面纯图标、窄屏带当前态文案，点击直接翻转升 / 降，不弹菜单）；工具条右端「出题」在弹窗内选知识库 / 文档范围后抽一轮，进入本轮态后工具条换成「本轮 x / n + 进度 + 已完成 + 退出」、左栏换成本轮清单（状态点标对 / 错 / 已展开）、右栏悬浮簇把重要性步进器换成只读「重要性 · 权重」、底栏给「交卷并看结果」，交卷后在作答区内联结算；工具条下左列 288px 题目列表、右列作答区。「归档 N」入口与正常题目互斥（带待清理计数），归档态收起筛选触发器、题型与搜索，只留题量（窄屏题量隐藏）；排序入口在表头常驻，阅读区提示条可「去回收站恢复原文」；左栏题目为常驻卡片（`surface` 底 + 发丝线 + 轻投影，7px 间距；选中用强调色浅底与实线描边），卡片顶行右端显示 `#id` 序号；右侧作答区按 760 版心居中（`.qm-qb-col`），题头已并入正文——序号与题型以 `.qm-qb-tagline` 紧贴题干上方，分类之外的信息（关联原文、重要性 ±1、复制、编辑、删除）全部收进右上 `.qm-qb-fab` 悬浮胶囊（不悬停 35% 不透明，右缘对齐版心，关联多条时展开菜单）；底栏同列，单选点选即判对错，主观题先展开参考答案；键盘 ←/→ 与底栏「上一题 / 下一题」同入口切题，重复按键、加载中、输入控件聚焦、锚定浮层与模态在场时不接管；左栏卡片摘要取纯文本摘要（围栏块剔除，SVG 成图记作〔图〕）。列表与作答区滚动都只走纵向：`.qm-qb-items` 与 `.qm-qb-reader-body` 均为 `overflow-y: auto` + `overflow-x: hidden`，卡片以 `flex: none` 固定高度（**不能**给卡片加 `overflow: hidden`：flex 子项 overflow 非 visible 时 `min-height: auto` 退化为 0，几十张卡片会被压成一行、题干与元信息被裁掉）；作答区内的代码块、表格、独立公式与内联 SVG 各自 `overflow-x: auto`，宽内容在块内滚动而不是把整屏拖成可横移的画布。否则 WebKit 会把被截掉的整行计入滚动内容宽度，移动端整列可被横向拖走并留在左移位置。底栏为 `div` 而非 `p`：内嵌分页条是 `nav`，段落只允许 phrasing content，留在 `p` 里会被浏览器提前闭合。 |
| `frontend/src/components/QmFilterPopover.vue` | 筛选浮层容器：锚定在工具条触发器旁的 Popover（Teleport 到 body + fixed，层级 104，介于弹窗遮罩与内部下拉之间），slot 承载三级筛选；定位与关闭复用 `useAnchoredLayer`，内部下拉菜单与选节面板同样 Teleport 到 body，按选择器判为浮层内部，点它们不会误关本层 |
| `frontend/src/components/QmTreeSelect.vue` | 小标题选择器：居中面板（560px，带搜索与路径底栏）承载层级大纲；触发器显示完整路径，祖先次级色、末段主色。层级数据量大，未用 185px 触发器下的 Popover |
| `frontend/src/components/QmRelationPicker.vue` | 关联位置选择面板：桌面端知识库 / 文档（可搜索）/ 小节三栏并排，`< 768px` 转为单栏三步切换，点小节即回填；支持带入阅读侧初始值 |
| `frontend/src/components/QuestionDialog.vue` | 新建 / 编辑弹窗：JSON 粘贴区置顶（新建态默认展开、编辑态默认收起；头部常驻填充式「粘贴并解析」按钮：输入框有内容直接解析，为空时读剪贴板，HTTP 等不可读环境下展开并聚焦、手动粘贴后再点一次；解析成功后自动收起并在头部回执结果）、表单、关联用 chips 展示并由面板添加；题型用 `QmRadioGroup`，正确答案 ≤4 项横排、5–7 项纵排、>7 项回退 `QmSelect` |
| `frontend/src/components/QuestionPanel.vue` | 阅读侧题目面板：按当前文档取题，可切「本篇 / 本小节」；条目为 `surface-2` 卡片（6px 间距），时间并入顶部行右端，小节名用次级色；点条目就地打开预览弹窗（不切模块），条目右上角「↗」另开标签页到题库作答；底部「＋ 新建题目」带当前文档与小节 |
| `frontend/src/components/QuestionPreviewDialog.vue`、`QuestionPreview.vue` | 阅读侧题目预览：620 宽三段弹窗、固定 `min(680px, calc(100dvh - 72px))`，打开即定尺寸，Esc 与遮罩关闭并把焦点还给触发条目；默认收起答案，点「先自己想一遍」才标出正确选项并展开解析（不判对、不记作答），「在题库打开」交接给题库页 |
| `frontend/src/components/QmPagination.vue` | 分页条：上/下页 + 「第 x / y 页」读数，`nav aria-label="分页"`、读数 `aria-live="polite"`、禁用态置灰；只带降级形态（无折叠页码组），供 288px 左栏使用 |
| `frontend/src/composables/useQuestionBank.ts` | 题库视图状态：三级筛选的级联清理与归档范围切换、`archiveCount` 入口计数（取 `page_size=1` 的 `total`，独立于当前列表）、分页状态（`page` / `total` / `goPage` / 跨页 `step`）、列表请求序号、排序设置（`setOrder`，只收 `asc` / `desc`）、当前题详情、重要性增减（`bumpImportance`，只改当前题与列表项的数值，不重拉列表）、保存（新建按方向定位页码）/ 单条删除 / `removeArchived` 调 `/purge-archived` 批量清理；保存成功后强制重取当前题详情，关联与正文即时更新 |
| `frontend/src/composables/useQuizRun.ts` | 出题本轮状态：`scope` 为弹窗内选定的知识库 / 文档出题范围（`openSetup` 带入题库当前筛选初始值，`setScopeCategory` / `setScopeDocument` 改选并重拉 `scopeDocuments` 文档候选与按范围 + 题型统计的 `scopeAvailable` 可抽总数，题型切换也会刷新；`roundScope` 在 `start` 时连同文档标题快照供结算卡显示）；`drawRound()` 按同一套 `scope` / 设置抽一套题供导出（不入本轮）；`start` 请求前快照范围与设置、防重入、丢弃退出后的晚到响应，按快照抽题（`count` / `types` / `weighted` / 每轮新 `seed`）、作答与展开状态按键为题目 id 保存、`move` / `jump` 只在本轮序列内移动、`finish` 定格用时、结算统计（单选对错 + 主观题自评数）、`exit` 清空全部本轮状态；不落库、不写 localStorage |
| `frontend/src/components/QuizSetupDialog.vue` | 出题设置：抽题范围按知识库 / 文档两级下拉（复用 QmSelect，文档下拉 searchable，未选知识库时禁用），收题量（步进 + 5/10/20 快捷）、题型（全部 / 仅单选 / 仅主观）、加权开关，并在命中不足时预告实际题量；导出区含「附带答案与解析」开关（受控 `withAnswer`，默认关）与「导出 PDF」「导出 Word」按钮，emit `export(format, withAnswer)` / `update:withAnswer` |
| `frontend/src/api/questions.ts` | 八个端点的封装（含 `buildQuiz` 与 `purgeArchived`），`sectionAnchor` 的三态：`null` 不过滤、`''` 只看整篇、非空按锚点过滤；`fetchQuestions` 返回分页对象，`fetchAllQuestions` 逐页取满供阅读侧使用 |
| `frontend/src/utils/markdown.ts` | 共享 markdown-it + texmath + 安全 SVG 实例：`createMarkdown()` 供文档纯净阅读（`read`），`renderMarkdown()` 供题目渲染，两者共用代码卡片（`.qm-code-card`）、表格容器（`.qm-table-wrap`）与围栏 SVG 图形（`.qm-svg-wrap`）规则——整段为 `<svg>…</svg>` 的围栏代码块直接成图，清洗或解析失败回退代码卡片；保留 `html: false`，仅放行 `data:image/svg+xml`、经 `DOMParser` 清洗的内联 `<svg>` 与围栏 SVG；另导出列表摘要 `plainExcerpt()` 与 SVG 围栏扫描 / 归一化 `svgFenceSources()` / `svgFenceKey()` |
| `frontend/src/utils/highlight.ts` | 内置逐行着色器：`highlightCode()` 输出带 `data-n` 行号的 `tk-*` 片段，`normalizeLang()` 归一语言别名；无外部依赖 |
| `frontend/src/utils/questionCopy.ts` | 题目复制工具：`buildQuestionMarkdown()` 拼 Markdown（题干 + 逐行选项，行尾两空格硬换行，围栏代码块内保持原样）；`copyQuestionImage()` 离屏挂载 `.qm-copy-card` 经 html-to-image 生成 2x PNG，生成 Promise 直接交给 `ClipboardItem`（`clipboard.write` 在点击手势栈内同步发起），无公式时跳过字体嵌入、有公式时只嵌入实际用到的 KaTeX 字体；内容只有题干与选项，不含答案、解析与题号分类 |
| `frontend/src/utils/quizExport.ts` | 出题导出：`exportQuizWord()` 用 docx 库打包标准 `.docx`（独立 markdown-it 实例不启 texmath，公式由 KaTeX 渲染成透明底图片内嵌进 Word（渲染失败回退 LaTeX 原文），SVG 围栏同样以离屏 PNG 居中内嵌（失败回退代码段落）；其余题干 / 选项 / 代码块 / 列表 / 表格 / 引用 / 链接转成 Word 段落与表格，答案与解析可选且用 `pageBreakBefore` 单独起页；`async` 返回后下载）；`exportQuizPdf()` 用 `.qm-pdf-block`（673px 宽、固定浅色令牌、`flow-root`）逐块 `html-to-image` 转 2x 画布，用 jsPDF 按 A4 流式排页（按画布实际宽换算 mm/px，超页块按页高切片、答案页另起页、页脚页码）。共用口径：题干 + 选项，可选附带答案与解析 |
| `frontend/src/utils/exportShared.ts` | 导出共享工具：`CopyableQuestion`、`buildQuestionBody()`（题干 / 选项 DOM，复制卡片与 PDF 分块共用，可并入题号 `.qm-pdf-no`）、`createOffscreenHolder()`、`downloadBlob()`（文档 Markdown 与出题 Word / PDF 共用下载）与 `exportStamp()` / `exportDateLabel()` |

### 跨模块与公共能力

| 来源 | 使用入口 | 协作边界 |
| :--- | :--- | :--- |
| [知识库](knowledge-base.md) | `outline.from_json()`、`Document.headings_json` | 关联写入时校验锚点命中当前大纲，并取标题快照；不复制大纲表 |
| [知识库](knowledge-base.md) · 删除链 | `documents/service.py:purge_document` → `detach_document` | 彻底删除文档只清关联，题目保留；软删文档保留关联但前端不提供跳转 |
| [知识库](knowledge-base.md) · 分类删除 | `categories/service.py:delete_category` → `move_questions_to_inbox` | 删知识库时题目迁入暂存箱，与文档同一处理 |
| [公共记录 · frontend-infra](shared.md#frontend-infra前端共享设施共享) | `useConfirm` / `useToast` | 删除走全局确认与轻提示 |
| [公共记录 · app-assembly](shared.md#app-assembly应用装配全局上下文) | `App.vue` | 双向跳转由根组件持 `qbFocus` 与 `kbTarget` 两个信号 |

## 关键链路

录题：表单（或先在粘贴区粘 JSON、解析回填字段）→ `POST /api/questions/create|update` → `_validate_content` 按题型校验（单选 ≥2 选项、标识不重复、答案命中）→ `_normalize_links` 逐条校验文档存在且锚点命中大纲 → 同事务写 `questions` 与 `question_links`。JSON 只是录入方式，不构成独立提交路径，编辑态也不会因走 JSON 而新建重复题。

筛选：知识库 → 文档 → 小标题逐级收窄，`/questions/list` 用 `IN` 子查询按 `question_links` 过滤，关联状态另用 `EXISTS`；切换知识库清空文档与小标题，切换文档清空小标题，避免留下不属于当前范围的条件。

分页与翻题：`/questions/list` 按 `asc` / `desc`（题目序号）排序后 `offset/limit` 取页，响应带 `total`（命中总数），默认每页 50、上限 200。左栏底栏左侧「第 x / y 题」按 `(页码 − 1) × 50 + 页内位次` 算跨页连续位次，右侧 `QmPagination` 只给上/下页与「第 x / y 页」读数——288px 左栏放不下折叠页码组。上一题 / 下一题页内移动，到页边界自动翻页并选中新页首条（反向取末条），到绝对首页 / 末页按钮置灰，不绕回另一端；键盘 ←/→ 与按钮同口径，长按连发、加载中、输入控件聚焦、锚定浮层与模态在场时不接管；筛选、题型、关键词、排序方式变更都回第 1 页，删题后页码越界夹到末页，新建按方向定位（desc 第 1 页、asc 末页）。翻页请求带请求序号，快速连点只认最后一次响应。

排序与序号：列表默认按题目序号（`questions.id`）排序，`/questions/list` 的 `order` 只收 `asc` / `desc`，默认 `desc`（新题在前）。列表表头的排序入口以图标表达当前态（窄屏另带文案），点击直接翻转升 / 降（不弹菜单），切态即重拉列表，上一题 / 下一题与「第 x / y 题」随之按新顺序走。序号在左栏卡片顶行右端与作答区题干上方各显示一处（`#id`，等宽数字、次级色），只作定位标识；归档态收起筛选与搜索时该入口仍在，因为归档列表同样有先后。改题不移动列表位置：排序不读 `updated_at`。

题目复制（2026-12-16）：作答区右上悬浮簇「复制」展开菜单「复制 Markdown / 复制为图片」，两种输出口径一致——只有题干与选项，不含答案、解析、题号与题型。Markdown 保留题干源码、选项逐行 `A. 内容`（行尾两空格硬换行）；图片走离屏 `.qm-copy-card`（固定浅色、640px 宽，块内重设浅色令牌，不继承深色主题与阅读字号），复用题干 / 选项 DOM 渲染后经 html-to-image 转 2x PNG 写剪贴板，代码块的「复制」按钮在卡片内隐藏；含公式时嵌入实际用到的 KaTeX 字体，无公式跳过字体嵌入。生成期间按钮禁用并显示「生成中」，成功 / 失败均有轻提示。

乱序已由出题承接（2026-12-11）：列表不再暴露 `random` 与 `seed`，随机只发生在「抽一轮题」这个动作里，范围是弹窗内选定的知识库 / 文档（默认带入当前知识库 / 文档筛选，可改选；关键词与小标题不参与），且不放回、一轮内不重复。

重要性：`questions.importance` 是用户对题目的主观评判，默认 0、整数、不设上下限。作答区右上悬浮簇的「重要性 − 值 +」是唯一入口，走 `POST /questions/importance`（`{id, delta}`，`delta` 只收 `-1 | 1`），服务端事务内读改写并返回详情；前端只回填当前题与列表项的数值，不重拉列表、不改排序，也不会清掉已选的作答状态。编辑弹窗与新建都不带该字段，改题不会重置它。加权口径落在出题：`/questions/quiz` 在 `weighted=true` 时权重取 `max(1, 1 + importance)`（负重要性夹到 1，仍可抽中），关闭后等概率；重要性本身仍只是可编辑的评判值。

出题：题库工具条「出题」→ 设置弹窗（抽题范围：知识库 / 文档两级下拉，默认带入当前的知识库 / 文档筛选，可改选且不改列表筛选；题量 / 题型 / 加权）→ `POST /questions/quiz` → 服务端用 `_list_conditions` 复用列表条件、题型多选补一条 `IN`，再以 `_weighted_sample` 按权重不放回抽题（`seed` 由前端每轮重抽）→ 返回整轮题目（含答案与解析）与 `{ total, requested }` → 前端进入本轮态：判分与答案展开都在本地，交卷只做统计，不再请求服务端。设置弹窗按所选范围与题型的可抽总数预估并提示「按实际数量出」；`total < requested` 时本轮按实际抽到的数量进入，不再二次提示。空结果不进入本轮，留在弹窗报错。

出题导出（2026-12-16）：设置弹窗「导出」区提供「导出 PDF / 导出 Word」与「附带答案与解析」开关（默认关，只含题干与选项；开则答案解析附后单独起页）。点导出按弹窗当前范围 / 题量 / 题型 / 加权经 `useQuizRun.drawRound()` 另抽一套（不进本轮、不改本轮状态），空结果显示轻提示不出文件；开关状态由父级持有、重开弹窗不丢；Word 走标准 `.docx` 异步打包下载，PDF 走离屏块截图 + jsPDF 分页异步下载（导出中按钮 loading / 禁用）。

阅读侧建题：右栏「题目 → ＋ 新建题目」把当前知识库、当前文档与当前阅读位置的小节作为关联面板的初始值——打开面板即定位到该文档并展开对应祖先，点小节即添加；不自动生成关联条目。题库页新建没有这层上下文，面板从第一个知识库开始。保存后自增 `questionToken` 让面板重拉。

双向跳转：题库点关联 → `App.openDocument` 携文档、知识库与锚点 → 知识库视图切库、选文档、定位锚点；阅读侧点题 → `App.openQuestion` → 题库视图按 `focus` 打开该题。

失效处理：锚点在最新大纲中不存在时，写入阶段直接拒绝（不会产生跳不过去的关联）。小节改名不影响关联——锚点是 UUID，与标题文字解耦；文档保存时 `sync_link_titles` 把新标题回写 `question_links.section_title`，阅读侧保存成功后自增 `questionToken` 让面板重拉。标题被删时关联保留旧快照，界面仍能看出曾对应哪一节，下次编辑该题由 `_normalize_links` 拒绝并要求重新选节。

归档待删除：文档进出回收站会触发 `refresh_archive_for_documents` 重算——题目关联的文档全部在回收站时写 `archived_at`，移出默认列表并只在「归档」范围可见；文档恢复后清空归档。彻底删除文档先取受影响题目再解绑，若再无存活来源则保持归档。归档只改可见性，删除仍需用户确认。

归档管理只做三件事：入口显示待清理数量（`archiveCount`，正常态也可见）、归档态「全部删除」（一次确认后走 `POST /questions/purge-archived` 单事务删除全部归档题、统一重拉——列表已分页，前端只持有当前页，按页面条目逐条删会漏掉其余）、提示条「去回收站恢复原文」（emit `open-trash`，复用顶层抽屉）。归档题的关联文档都在回收站，三级筛选在其上恒为空，故归档态直接收起筛选触发器、题型与搜索。

## 边界

- 不做复习调度（到期队列 / 评级 / 复习日志），题目除重要性（`importance`）外不带难度、标签与来源字段。出题按弹窗内选定的知识库 / 文档范围抽一轮、可限量与按重要性加权，但**本轮不落库**：没有轮次表、没有作答记录与错题本，退出或刷新即丢；「再出一轮」只是同条件重抽，不复现上一轮。
- 删除题目为物理删除，不进文档回收站；文档回收站只管文档。
- 列表按页返回（默认 50 条 / 页，上限 200），不做「加载更多」与无限滚动：题量增长后要的是定位能力，持续追加既解决不了首屏体量，也让内存继续累积。阅读侧「题目」面板是唯一例外——按单篇文档逐页取满后在本地切「本篇 / 本小节」，那里没有翻页动作。
