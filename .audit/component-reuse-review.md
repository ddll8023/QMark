# QMark 前端组件与样式合规审查（终版）

- 范围：`frontend/src` 全部视图与组件 + `styles/tokens.css`；技术栈 Vue 3 + TS + 原生 CSS（无 Tailwind 依赖，样式单点在 tokens.css 1760 行 + 少数 scoped style）
- 方法：frontend-design 组件复用审查 SOP 四步（建映射 → `audit_component_reuse.py` 盘点 → 语义复核三批 → 本报告）；底稿见同目录 `component-reuse.md` / `.json`
- 性质：只读审查，未修改任何业务代码，未启动服务、未做渲染实测（无截图、无浏览器核对，对比度/触屏表现未经实测）

## 一、模块与页面地图

| 层 | 内容 |
| :--- | :--- |
| 壳 | `App.vue`（登录态 useAuth + 三模块挂载）、`TopBar.vue`（知识库/题库/书库切换 + 个人菜单） |
| 页面 | `views/AuthView` 登录、`views/LibraryView` 知识库（目录+正文+大纲/题目）、`views/QuestionBankView` 题库、`views/BooksView` 书库 |
| 共享组件（Qm*） | QmButton、QmSelect、QmTreeSelect、QmTooltip、QmPagination、QmFilterPopover、QmRelationPicker；浮层基建 `useAnchoredLayer`（Teleport/fixed/高度夹取/Esc 栈/焦点归还） |
| 全局浮层 | ConfirmDialog、ToastStack（useToast）、ContextMenu、TrashDrawer / WorkTrashDrawer |
| 业务弹窗 | DocumentDialog/Editor、QuestionDialog/Panel/Preview、QuizSetupDialog、Book*、Work*、Author*、CategoryDialog、SettingsDialog、ExportDialog、OutlinePanel、LibraryListView 等约 30 个 |
| 样式 | `styles/tokens.css`：明暗语义令牌 + 全部组件样式（.qm-btn/.qm-input/.qm-seg/.qm-switch/菜单/弹窗/抽屉/滚动条）；scoped style 仅 BooksView 等少数文件 |

skill 映射：QmButton→Button、QmSelect→Select、QmTreeSelect→TreeSelect、QmTooltip→Tooltip、QmPagination→Pagination、ConfirmDialog→AlertDialog、ToastStack→Toast、ContextMenu→Popover(Menu)、TopBar→TopBar、TrashDrawer→Drawer、.qm-scrim+表单弹窗→ModalDialog、.qm-seg→Segmented、.qm-switch→Switch。无 QmInput 组件（以 `.qm-input` 样式类代偿）、无 Skeleton、无 CommandPalette（项目无此入口，不判缺失）。

## 二、盘点核销（401 候选 → 210 去重位置）

| 命中类型 | 数量 | 核销结论 |
| :--- | :--- | :--- |
| native-button + duplicate(Button) | 131 处 `<button>`（每处双计） | 组件内部（QmSelect 触发器、QmPagination、QmTreeSelect 三角、ContextMenu 项、TopBar）与已封装微控件（.qm-seg-item、.qm-mini、.qm-fmt-btn、菜单项）占绝大多数；业务层真裸写集中在 DocumentEditor 格式条 9 处、BooksView 的 .qm-link-btn/.qm-table-title-btn/.qm-side-add/.qm-side-edit、BookDialog .qm-book-fold-btn。QmButton 用法 148 处，覆盖全部对话框动作区 |
| native-input-text | 60 | `.qm-input` 类 47 处（样式封装，非组件，见批次2判定）；组件内部搜索框（QmSelect/QmTreeSelect/OutlinePanel）复用同一类；`type=file` 3 处均为 sr-only 隐藏输入由按钮触发（LibraryView:950-951、BookChapterImportDialog:140），属可接受模式 |
| native-title | 12 + 2 处动态绑定 | **真问题**，见 F3 |
| raw-confirm | 1 | 误报：ConfirmDialog.vue:13 是内部函数名 |
| duplicate Select/TopBar/Toast | 3 | 误报：同名变量/组件引用（useQuestionBank 的 select()、App.vue 的 <TopBar>、useToast 的 toast 变量） |
| 原生 select / checkbox / radio / date / range / window.alert·confirm·prompt | 0 | 全项目 grep 为零，拦截表干净；多选/单选用 .qm-seg 与 .qm-switch（button role=switch，aria-checked 完整，ExportDialog:51-57 为例） |

## 三、批次1：共享组件逐个判定（判据 E，证据来源：源码）

| 组件 | 判定 | 合规点 | 缺口 |
| :--- | :--- | :--- | :--- |
| QmButton | **合规（标杆）** | primary/secondary/text/danger × sm28/md34/lg44、图标方档、loading 宽度锁定（tokens 加载态）、active scale、iconOnly 未给 ariaLabel 时告警 | danger 与 danger-solid 双名别名并存（tokens 注释自认兼容旧调用），冗余但无害 |
| QmSelect | 合规 | Teleport+fixed、232px 上限与可用空间夹取（useAnchoredLayer）、选项 32px、触发器与菜单全键位（↑↓Home/End/Enter/Space/Esc）、listbox/option/aria-selected、选中/ Esc 焦点归还 | Tab 离开菜单 hide(false) 不归还焦点，已聚焦选项被卸载后焦点落 body（小缺口） |
| QmTreeSelect | 合规（已声明例外） | 多级二十节以上改居中面板已获用户同意（文件头注明对 form/tree-select.md Popover 选型的例外）；role=tree/treeitem、APG 左右箭头展开折叠、Esc 栈、Teleport | 活动行无 aria-activedescendant，读屏不播报当前行（容器聚焦+视觉高亮） |
| QmTooltip | **不合规** | hover 300ms 延时、focusin 立即、左右视口夹取、滚动收起 | **无 Teleport**（fixed 留原地）：滤镜祖先下定位基准被换（F1）；role=tooltip 无 id、触发器无 aria-describedby |
| QmPagination | 合规（降级形态） | 288px 窄栏只留上/下页+读数已有文件头说明；aria-live 读数、tabular-nums（tokens:1281）、边界禁用 | 无页码组/跳页/aria-current，宽容器复用时须补完整形态（现仅窄栏一处使用） |
| ConfirmDialog | 基本合规 | Teleport、默认焦点在「取消」安全侧、danger 实底、Esc=取消 | 无焦点陷阱；关闭不归还触发元素焦点；遮罩点击关闭（=取消，安全侧，但与 AlertDialog「禁遮罩关闭」字面契约不符） |
| ToastStack/useToast | 部分合规 | Teleport、role=status+aria-live、悬停暂停倒计时、间隔 5s | **z-index 95 低于遮罩 100**（F4）；焦点进入不暂停倒计时（仅 mouseenter 暂停）；resume 续满 5s 而非剩余；关闭按钮热区过小（tokens:1147 padding 0 2px） |
| ContextMenu | 基本合规 | Teleport、menu/menuitemradio+aria-checked、打开聚焦首项、↑↓ 循环、视口翻转 | 无 Home/End 与类型速查；关闭不归还焦点；window capture 滚动关闭会误关菜单自身滚动（长菜单场景） |
| QmFilterPopover | 基本合宽 | Teleport、子浮层 isInside 豁免、高度夹取、aria-haspopup/expanded | 打开不移动焦点（role=dialog 但焦点停留在触发器，Tab 顺序可达控件，属弱模态，可接受） |
| TopBar 个人菜单 | 基本合规 | 打开聚焦首项、↑↓ 循环、Esc 归还+stopPropagation、外部 mousedown 关闭 | 无 Home/End；Tab 离开菜单后菜单不关 |
| useAnchoredLayer | 合规（基建标杆） | Esc 浮层栈、焦点归还、滚动/resize 跟随、双侧高度夹取、卸载释放栈位 | 无 |

## 四、批次2：业务页面与弹窗

- **绕过 QmButton 的真裸写**：仅余行内微控件体系（tokens 已声明边界：.qm-mini/.qm-fmt-btn/.qm-lib-more 等尺寸由行高决定、不套 28px 档），与 QmButton 并行但有文档边界，判合规例外；BooksView 的 .qm-link-btn（1598）、.qm-table-title-btn（1772）各自定义文本按钮样式且同页也在用 QmButton text 变体，无边界说明，记双轨小缺口（建议收敛到 text 变体或补注释）。
- **Input 契约**：全项目无 QmInput 组件，47 处原生 `<input class="qm-input">` + `.qm-field` 构成样式层封装，观感统一但无组件级错误态/字数/校验契约，各 Dialog 自管（.qm-field-error、.qm-dialog-msg 常驻占位）。按判据 E 判「样式封装合规、组件契约部分」，属架构选择记录，非本次缺陷。
- **变体语义（B）**：删除类总体正确（BookReaderView:385 删除本章=danger、解除收录=text 的区分是正例）；缺口两处：BooksView:1200 删除版本用 text（有 danger 确认框兜底，视觉降级）；WorkList:273、BooksView:841 批量条「取消」用 text 而非 secondary（上下文条低权重，可接受边缘）。
- **≤4 项不用下拉（B）**：总体优秀（题型/主题/字号/打开方式/录入方式全走 .qm-seg）；两处例外见 F10。
- **纯计数 Tag（B）**：BooksView:922 `.qm-badge`「N 本 · M 篇」为纯计数药丸，文案口径与工作台计数一致性可辩护，记观察项。
- **弹层选型（C）**：全局以居中面板（.qm-scrim）承载编辑表单是既有设计系统（设置弹窗即时生效、含嵌套选择面板用更高 z 层叠），与 skill「中等复杂度编辑用 Drawer」分工不同，但项目未建第二套编辑容器，不判缺陷；TrashDrawer 走右侧 Drawer 合规。真问题是详情抽屉与编辑弹窗同开（F11 说明中降级为观察）：BooksView:216-220 openEditBookDialog 只置 bookDialogOpen 不关 drawerOpen，1072 抽屉遮罩与 1235 BookDialog 同为 aria-modal 双层并存，Esc 焦点归属靠 Teleport 顺序较劲，建议打开编辑时先关抽屉或保存后重开——列入观察项待产品确认。
- **行内操作可达性**：.qm-doc-more/.qm-lib-more/.qm-qpanel-jump 在无 hover 时常显（tokens:1638），.qm-code-copy、.qm-trash-acts 同样有 hover:none 规则——体系完整，独缺书库 .qm-side-edit（F2 附）。

## 五、批次3：样式与令牌层

- **令牌结构**：明/暗语义成对完整（--bg/--surface/--text/--line/--accent/--danger/--ok/--chip/阴影/玻璃/滚动条），切换走 html[data-theme] 且有首帧内联脚本，合规。缺：--on-accent 类「强调色上文字色」令牌，#fff 在 primary/danger 实底、菜单悬停、任务勾选处多处直写（tokens 内约 6 处）。
- **硬编码泄漏（项目级）**：`.vue` 文件内 `#hex` 仅 3 处（WorkList:575、WorkTrashDrawer:271、BooksView:2221，均 #fff on-accent 语境）、`rgba()` 仅 5 处（BooksView:2174/2209/2218/2221 阴影与图片渐变、WorkImportDialog:265）。总量极小，判基本合规，建议 F 级收敛时一并令牌化（图片渐变需新增语义令牌或注明豁免）。
- **字号底线**：<11px 文本见 F8；9px 的 .qm-tree-tri/.qm-outline-tri 三角与 10px 任务勾选属装饰字形，不计入。
- **动效**：--dur 150ms、--ease 与 skill 同源；全局 `@media (prefers-reduced-motion)` 在 tokens:1760 一刀切关闭 transition/animation，齐全；代价是侧栏收起瞬时完成（可接受）。偏差：侧栏/右栏宽度过渡 220ms 且动画 width 属性（tokens:311/316/664/669，移动端抽屉 transform 1653-1680 的 220ms 时长亦超 120–180ms 区间），布局动画可改 transform 或缩短，非缺陷级。
- **玻璃层**：backdrop-filter 仅三处控制层（TopBar 153、悬浮工具条 740、题库悬浮簇 1302），正文卡片未复用，合规；reduced-transparency 降级只覆盖前两处（F9）。
- **焦点可见**：全局 `button:focus-visible,[tabindex]:focus-visible` 2px accent 描边（tokens:124 附近）覆盖完整；输入类 :focus 边框代替 outline 且有背景变化。不合规面仅在不可聚焦的 clickable li/article（F2）与全部弹窗缺焦点陷阱（F6）。
- **滚动条**：全局原生轻档（12px 热区/8px 视觉、hover 加深、Firefox fallback）等价于 skill ScrollArea 的 native 模式，合规。scrollbar-gutter 已覆盖 docs/pane/stage/dialog-body/trash-list/qb-items/drawer-body 等 7 类容器；缺口 4 处：.qm-settings-body、.qm-select-list、.qm-rp-list、.qm-filter-pop（观察项，内容宽度跳动幅度小）。
- **层级梯队**：菜单 90 < toast（应高于遮罩，实际 95）< 弹窗 100 ≤ 抽屉 101 < 筛选 104 < 下拉 105 < 选节/关联 108 < 确认 110 < tooltip 120，各处注释自洽但无集中层级表；唯一错位是 toast（F4）。
- **图标**：内联 SVG 描边 1.7–2.2 混用（btn 1.75、caret 1.8、check 2.2、menuitem 1.7），光学重量不齐，观察项。
- **Loading/Skeleton**：QmButton spinner + 局部文案（role=status）+ 题库进度条在用；无 Skeleton 组件，首屏以文本占位，CLS 风险低（定高容器普遍），记未检查（无渲染证据）。

## 六、判据 A–E 汇总

| 判据 | 结论 |
| :--- | :--- |
| A 依赖契约 | 通过。无组合组件内联按钮/下拉样式；QmSelect/QmTreeSelect 触发器共用 .qm-select-trigger 一套样式，QmRelationPicker 复用 QmButton。仅 .qm-link-btn/.qm-table-title-btn 两类业务文本按钮与 QmButton text 并行（小缺口） |
| B 变体选择 | 基本通过。删除 danger 覆盖率高（2 处弱化）、≤4 枚举普遍走 seg（2 处例外）、纯计数药丸 1 处观察 |
| C 弹层选型 | 基本通过。锚定浮层全员 Teleport（QmTooltip 例外，F1）；居中面板编辑流为项目既有系统与 skill Drawer 分工不同（观察）；详情抽屉+编辑弹窗双模态并存 1 处（观察） |
| D 规范复用 | 不通过（局部）。令牌/动效/ reduced-motion/滚动条体系完整；硬编码色值总量极小；但 F1（Tooltip 未 Teleport）、F4（toast 层级）、F9（fab 玻璃降级缺失）三处系统性缺口 |
| E 组件契约合规 | QmButton/QmSelect/useAnchoredLayer 合规标杆；QmTooltip 不合规；Confirm/Toast/ContextMenu/TopBar 菜单为「骨架合规、焦点闭环各缺一角」；Pagination 窄栏降级形态有据 |

## 七、问题清单（已满足「证据确凿 + 现在可观察损害 + 唯一推荐动作」三判据）

| 编号 | 位置 | 问题与证据 | 影响 | 推荐动作 |
| :--- | :--- | :--- | :--- | :--- |
| F1 | `components/QmTooltip.vue` 模板（fixed span 无 Teleport）；`views/LibraryView.vue:910,935` | Tooltip 在毛玻璃工具条（tokens:740 backdrop-filter）内以 fixed 定位，滤镜祖先创建 containing block，按视口坐标计算的 left/top 相对工具条偏移；项目 2026-12-11 既有裁定已记录同坑并在题头弃用该组件 | 目录/大纲展开收起提示显示错位（可能贴边或被裁） | 给 QmTooltip 加 Teleport 到 body（与 QmSelect 同路）；或该两处弃用 Tooltip 改 aria-label（按钮已有 aria-label，删 Tooltip 即可） |
| F2 | `views/BooksView.vue:602,613,624,635,646,657,676`（li @click）、`:918`（shelf-card article @click）、`:683-684,1415-1435` | 侧栏分类与专题卡片只有 @click、无 tabindex/role/键盘事件（全文件 keydown/tabindex 检索为零）；专题「⋯」默认 opacity:0 仅 hover/focus-visible 显示，无 hover 设备无常显规则，且只有原生 title 无 aria-label | 键盘用户无法切换馆藏范围/专题；触屏用户看不到编辑专题入口 | li/article 改为 button 承载点击（或补 tabindex+Enter/Space）；.qm-side-edit 补 aria-label 并在 @media (hover:none) 常显（参照 tokens:1638 的 .qm-doc-more 规则） |
| F3 | `components/DocumentEditor.vue:1130-1139`（9 处）、`views/BooksView.vue:654,684` 及动态 `:title` `:700,1148`、`components/BookReaderView.vue:357` | 14 处原生 title 提示（脚本命中 12 + 动态绑定 2） | 触屏无提示、键盘聚焦不保证出现、与全局 Tooltip 风格撕裂；星级按钮语义只写在 title 里 | 统一改 QmTooltip（依赖 F1 先修）；纯图标按钮同时补 aria-label |
| F4 | `styles/tokens.css:1131`（.qm-toasts z-index:95） vs `:803/:1054`（遮罩 100）、`:811`（确认 110） | Toast 层级低于弹窗/抽屉遮罩：如 BooksView:540 删除版本后 pushToast 时详情抽屉遮罩仍开，提示被半透明遮罩盖住且不可点 | 弹窗/抽屉打开期间的回执（含撤销类操作）不可见不可达 | .qm-toasts z-index 提至确认框之上（建议 115，与 tooltip 120 拉开一级并注释梯队） |
| F5 | `components/QuestionPanel.vue:53-71` | load() 无请求序号/AbortController，watch 快速切换 documentId 时旧响应后到覆盖 questions 并把 loading 置 false | 面板显示上一文档的题目（在错文档下阅读/出题的错误依据） | load 增加递增序号守卫（仅最新请求允许写回），finally 同理 |
| F6 | 全部弹窗（ConfirmDialog、Qm-scrim 系 Dialog、QmTreeSelect/QmRelationPicker 面板） | 打开仅初始聚焦（各 Dialog 的 ref().focus()），无 Tab 焦点陷阱（全仓检索无 trap 实现）；除 QuestionPreviewDialog:45 外其余弹窗关闭不归还焦点 | 键盘 Tab 可达遮罩后背景的可交互元素，aria-modal 语义落空；关弹窗后焦点落 body | 在 .qm-scrim 层或 useAnchoredLayer 之外建共享焦点陷阱 composable（Tab 循环 + 关闭归还），各弹窗接入 |
| F7 | `styles/tokens.css:396,399,444,593,728,1223,1247,1260,1519,1521`；`components/WorkList.vue:576`、`WorkTrashDrawer.vue:272` | 12 处文本字号 10–10.5px（分组行尾计数、库标签、代码头、outline 计数、徽章、题号、面板元信息、作品计数），低于既有「辅助文字不低于 11px」标准 | 小字信息在普通屏上难读（计数/来源类信息首当其冲） | 上述文本统一抬至 11px（装饰字形 9px 三角、10px 任务勾选除外） |
| F8 | `styles/tokens.css:1302-1303` vs `:745-746` | .qm-qb-fab 用 backdrop-filter 毛玻璃，prefers-reduced-transparency 规则只含 .qm-topbar 与 .qm-toolbar | 选了减少透明的用户仍在题库悬浮簇看到毛玻璃 | 把 .qm-qb-fab 加入 reduced-transparency 规则并给实底 |
| F9 | `components/BookChapterImportDialog.vue:30-35,143`；`components/QuestionDialog.vue:76,413` | 4 项拆章规则与正确答案（A–D）走 QmSelect 下拉；同类 4 项枚举在设置页/题型处均走 .qm-seg | 多一次点击与视线跳转，与既有 ≤4 平铺约定不一致 | 改 .qm-seg 平铺（正确答案 seg 选项随 options 动态生成） |

## 八、观察项（未达缺陷判据，不列入处置，仅备查）

1. BooksView:1199-1200 删除版本用 text 变体（有 danger 确认框，视觉弱化）；WorkList:273、BooksView:841 批量条取消用 text。
2. BooksView:922 纯计数 .qm-badge；BooksView:216-220 编辑弹窗与详情抽屉双模态并存（建议开编辑时关抽屉，待产品确认交互意愿）。
3. 全部编辑表单用居中 Modal 面板而非 Drawer（项目既有系统，迁移成本远超收益，除非另行立项）。
4. .qm-link-btn / .qm-table-title-btn 与 QmButton text 并行无边界注释；danger/danger-solid 双名别名。
5. 宽度过渡 220ms（tokens:311/316/664/669）与移动抽屉 transform 220ms 超 120–180ms 区间；进度条 width 过渡 1421。
6. scrollbar-gutter 未覆盖 .qm-settings-body、.qm-select-list、.qm-rp-list、.qm-filter-pop。
7. QmSelect Tab 离开焦点落 body；QmTreeSelect 活动行无 aria-activedescendant；ContextMenu 无 Home/End 且自身滚动会触发 window capture 关闭；TopBar 菜单 Tab 不关；Toast 焦点进入不暂停、resume 续满时长、关闭按钮热区小；Confirm 遮罩点击=取消与 AlertDialog 字面契约偏差。
8. tokens 内 #fff 未令牌化（on-accent 文字）、图标描边 1.7–2.2 混用、z-index 无集中层级表、无 Skeleton（未渲染实测无法确认 CLS）。
9. `.vue` 内硬编码色值 8 处（3×#fff、5×rgba）未令牌化。

## 九、未检查限制

未做渲染实测：对比度数值、窄屏工具条实际表现、CodeMirror 阅读区、图表/图片叠层色值均未经浏览器验证；「影响」为源码级因果判定。焦点陷阱缺失为全仓文本检索结论（无 trap 实现），未逐个弹窗实测 Tab 路径。
