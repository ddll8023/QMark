<!-- 题库视图：桌面端工具条横跨两列，其下左侧 288px 题目列表、右侧作答区按 760 版心居中，三级筛选收进工具条的锚定 Popover；列表分页（默认 50 条 / 页），底栏左侧「第 x / y 题」按跨页连续位次计、右侧分页条只给上/下页与页读数；上一题 / 下一题到页边界自动翻页，键盘左右方向键与底栏按钮同口径（输入中、弹窗与浮层在场时不接管）；排序入口在列表表头点击直接翻转升 / 降；出题是本页功能而非独立模块——工具条右端「出题」按弹窗内选定的知识库 / 文档范围抽一轮，工具条换成进度条、左栏换成本轮清单、右栏直接作答，交卷后在作答区内联结算；≤ 768px 切换为列表与作答两段式全屏视图，工具条压成单行（筛选图标化、搜索折叠为开关、题量让位给列表底部计数）；单选即时判对错，主观题先展开再对照；题头并入正文只留序号与题型，分类、关联、重要性 ±1、复制、编辑与删除收进右上悬浮簇。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import ContextMenu from '../components/ContextMenu.vue'
import type { ContextMenuItem } from '../components/ContextMenu.vue'
import QuestionDialog from '../components/QuestionDialog.vue'
import QuizSetupDialog from '../components/QuizSetupDialog.vue'
import QmButton from '../components/QmButton.vue'
import QmFilterPopover from '../components/QmFilterPopover.vue'
import QmPagination from '../components/QmPagination.vue'
import QmSelect from '../components/QmSelect.vue'
import QmSegmented from '../components/QmSegmented.vue'
import QmTreeSelect from '../components/QmTreeSelect.vue'
import type { QuestionPayload } from '../api/questions'
import type { QuestionDetail, QuestionType } from '../api/types'
import { messageOf } from '../api/client'
import { hasOpenLayer } from '../composables/useAnchoredLayer'
import { requestConfirm } from '../composables/useConfirm'
import { pushToast } from '../composables/useToast'
import { PAGE_SIZE, useQuestionBank } from '../composables/useQuestionBank'
import { useQuizRun } from '../composables/useQuizRun'
import { plainExcerpt, renderMarkdown } from '../utils/markdown'
import { relativeTime } from '../utils/format'
import { buildQuestionMarkdown, copyQuestionImage } from '../utils/questionCopy'
import { exportQuizPdf, exportQuizWord } from '../utils/quizExport'

const QUESTION_TYPE_SEG_OPTIONS: { value: 'all' | QuestionType; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'single_choice', label: '单选' },
  { value: 'short_answer', label: '简答' },
  { value: 'concept_derivation', label: '概念/推导' },
]

/**
 * focus 由根组件按深链（?module=bank&question=<id>）传入：挂载时直接打开该题。
 * token 用来区分同一道题的重复请求。
 * open-document 反向跳回知识库，带上文档、知识库与小标题锚点。
 */
const props = withDefaults(defineProps<{ focus?: { id: number; token: number } | null }>(), { focus: null })

const emit = defineEmits<{
  'open-document': [payload: { documentId: number; categoryId: number; anchor: string }]
  /** 归档题的原文在回收站：把「去恢复」交给顶层的回收站抽屉，题库不复制一份恢复入口。 */
  'open-trash': []
}>()

const bank = useQuestionBank()
const { categories, documents, headings, questions, current, loading, error, archiveCount, page, total, filter } = bank
/** 出题本轮：与题库列表分开持有，退出即清空；作答与结算都发生在本页骨架内。 */
const quiz = useQuizRun()
/** 模板里用解构出的 ref 直接判断，避免到处写 `quiz.xxx.value`。 */
const {
  active: quizActive,
  finished: quizFinished,
  setupOpen: quizSetupOpen,
  loading: quizLoading,
  error: quizError,
  items: quizItems,
  index: quizIndex,
  setup: quizSetup,
  scope: quizScope,
  roundScope: quizRoundScope,
  scopeDocuments: quizScopeDocuments,
  scopeAvailable: quizScopeAvailable,
  result: quizResult,
  reviewing: quizReviewing,
} = quiz

/** 结算卡开关：交卷后显示，点清单回看某题时让位给题卡。 */
const quizShowSummary = computed<boolean>(() => quizActive.value && quizFinished.value && !quizReviewing.value)

/** 工具条进度：交卷后固定满格，读数改为「已结束」，避免「1 / 1」在结算后仍像进行中。 */
const quizProgress = computed<number>(() => {
  if (quizFinished.value) return 100
  return ((quizIndex.value + 1) / Math.max(1, quizItems.value.length)) * 100
})

/** 结算后回看某题：切回题卡，作答与答案保留只读展示。 */
function reviewQuestion(index: number): void {
  quiz.jump(index)
  quiz.review()
}

/** 结算用时：elapsedMs 在交卷时定格，这里做展示格式化，模板不必调函数。 */
const quizElapsed = computed<string>(() => {
  const seconds = Math.floor(quiz.elapsedMs.value / 1000)
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
})

const TYPE_LABEL: Record<QuestionType, string> = {
  single_choice: '单选',
  short_answer: '简答',
  concept_derivation: '概念/推导',
}

/** 作答状态按题重置：换题即清空选择与展开状态；移动端默认停留在列表，深链直达时进入作答视图。
 *  本轮态的状态由 useQuizRun 持有，这里只服务浏览态。 */
const localChosen = ref<string | null>(null)
const localRevealed = ref(false)
const mobilePane = ref<'list' | 'reader'>(props.focus ? 'reader' : 'list')
const dialogOpen = ref(false)
const editing = ref(false)
const dialogSaving = ref(false)
const dialogError = ref<string | null>(null)
const keyword = ref('')
/** 窄屏把搜索框收成开关，展开后插入工具条第二行；桌面下输入框常驻、开关不显示。 */
const searchOpen = ref(false)
/** 批量清理进行中：按钮置灰，避免重复提交。 */
const cleaning = ref(false)
/** 出题导出进行中的格式：两种导出共用一套抽题参数，导出期间两个按钮都禁用避免重复生成。 */
const exporting = ref<'pdf' | 'word' | null>(null)
/** 导出附带答案与解析：受控状态放在父级，关闭再打开弹窗不丢（默认仅题目）。 */
const exportWithAnswer = ref(false)

/** 三级筛选的空值用 null / 空串统一表示「不限」，与 store 的过滤条件保持同源。 */
const categoryFilterOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部知识库' },
  ...categories.value.map((item) => ({ value: item.id as number | null, label: item.name })),
])
const documentFilterOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部文档' },
  ...documents.value.map((item) => ({ value: item.id as number | null, label: item.title })),
])
/** 选节面板的头部说明：与第二级筛选同源，避免两处各算一遍。 */
const filterDocumentTitle = computed<string>(() => {
  const id = filter.documentId
  if (id === null) return ''
  return documents.value.find((item) => item.id === id)?.title ?? ''
})

const currentIndex = computed<number>(() =>
  questions.value.findIndex((item) => item.id === current.value?.id),
)

/** 当前题在全部命中结果里的序号（跨页连续）：第 n 题 = (页码 − 1) × 每页条数 + 页内位次。 */
const currentNumber = computed<number>(() => {
  if (currentIndex.value < 0) return 0
  return (page.value - 1) * PAGE_SIZE + currentIndex.value + 1
})

/** 总页数：题量为 0 时仍按 1 页展示，与分页条读数一致。 */
const pageCount = computed<number>(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))

/** 排序方向只留升 / 降：乱序已由出题承接（任务表 2026-12-10「乱序功能改成单独的出题模块」）。
 *  表头入口的当前态文案只区分方向，窄屏时与图标一起显示。 */
const sortLabel = computed<string>(() => (filter.order === 'asc' ? '升序' : '降序'))

/** 排序入口的读屏说明：说清当前态与点击后的目标态，不只依赖图标方向。 */
const sortHint = computed<string>(
  () => `当前${sortLabel.value}，点击切换为${filter.order === 'asc' ? '降序' : '升序'}`,
)

/** 点击即切换方向：不弹菜单，直接让 setOrder 翻转并回第 1 页。 */
function toggleOrder(): void {
  void bank.setOrder(filter.order === 'asc' ? 'desc' : 'asc')
}

/** 绝对首页 / 末页：跨页翻题到端点即止，按钮置灰给出行边界，不绕回另一端。 */
const atFirstQuestion = computed<boolean>(() => page.value <= 1 && currentIndex.value <= 0)
const atLastQuestion = computed<boolean>(
  () => page.value >= pageCount.value && currentIndex.value >= questions.value.length - 1,
)

/** 筛选触发器上的计数：让收进 Popover 的条件仍能在工具条上看出是否生效。 */
const activeFilterCount = computed<number>(() => {
  let count = 0
  if (filter.categoryId !== null) count += 1
  if (filter.documentId !== null) count += 1
  if (filter.sectionAnchor) count += 1
  if (filter.type !== null) count += 1
  if (keyword.value.trim()) count += 1
  return count
})

/* ── 作答区取数：本轮态优先，否则取题库选中题 ──
   同一套模板服务「浏览」与「出题中」两种态，避免维护两份题干 / 选项 / 答案结构。 */
const activeQuestion = computed(() => (quiz.active.value ? quiz.current.value : current.value))
const activeChosen = computed<string | null>(() =>
  quiz.active.value ? quiz.chosen.value : localChosen.value,
)
const activeRevealed = computed<boolean>(() => {
  if (!quiz.active.value) return localRevealed.value
  const item = quiz.current.value
  return item ? Boolean(quiz.revealed[item.id]) : false
})
const activeIsChoice = computed<boolean>(() => activeQuestion.value?.type === 'single_choice')
const activeShowAnswer = computed<boolean>(() => activeRevealed.value)
const activeCorrect = computed<boolean>(
  () => activeChosen.value !== null && activeChosen.value === activeQuestion.value?.answer,
)

/** 上一题 / 下一题的可用性与序号：两态共用一套读数。 */
const activeFirst = computed<boolean>(() =>
  quiz.active.value ? quiz.index.value <= 0 : atFirstQuestion.value,
)
const activeLast = computed<boolean>(() =>
  quiz.active.value ? quiz.index.value >= quiz.items.value.length - 1 : atLastQuestion.value,
)
const activeNumber = computed<number>(() =>
  quiz.active.value ? quiz.currentNumber.value : currentNumber.value,
)
const activeTotal = computed<number>(() =>
  quiz.active.value ? quiz.items.value.length : total.value,
)

/** 本轮出题范围摘要：取开始出题时固化的 roundScope（含文档标题快照），结算卡按它显示。 */
const quizScopeLabel = computed<string>(() => {
  const parts: string[] = []
  if (quizRoundScope.categoryId === null) parts.push('全部知识库')
  else parts.push(categories.value.find((item) => item.id === quizRoundScope.categoryId)?.name ?? '所选知识库')
  if (quizRoundScope.documentId !== null) {
    parts.push(quizRoundScope.documentTitle ?? '所选文档')
  }
  return parts.join(' · ')
})

/** 出题弹窗的文档下拉候选：取弹窗范围自己加载的文档列表，与列表筛选的文档互不影响。 */
const quizDocumentOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部文档' },
  ...quizScopeDocuments.value.map((item) => ({ value: item.id as number | null, label: item.title })),
])

/** 本轮清单的状态点：单选按对 / 错，主观题按是否已展开参考答案。 */
function quizStateOf(item: QuestionDetail): { cls: string; mark: string } {
  const answered = quiz.answers[item.id] !== undefined
  const revealed = Boolean(quiz.revealed[item.id])
  if (!answered && !revealed) return { cls: '', mark: '' }
  if (item.type === 'single_choice') {
    return quiz.answers[item.id] === item.answer ? { cls: 'ok', mark: '✓' } : { cls: 'no', mark: '✕' }
  }
  return revealed ? { cls: 'done', mark: '·' } : { cls: '', mark: '' }
}

/** 抽题权重：与后端同一条口径，只用于展示「这道题为什么容易被抽到」。 */
function quizWeight(importance: number): number {
  return Math.max(1, importance + 1)
}

watch(current, (value) => {
  localChosen.value = null
  localRevealed.value = false
  if (!value) mobilePane.value = 'list'
})

/** 关联标签：有小标题时显示到小节，整篇文档时标注「整篇」；已删文档只展示不跳转。 */
function linkLabel(link: { document_title: string; section_title: string }): string {
  return link.section_title ? `${link.document_title} › ${link.section_title}` : `${link.document_title} · 整篇`
}

/** 悬浮簇只放得下一颗关联图标：路径进提示层，多条时按钮上带数量、点击开菜单。 */
const linkMenu = ref({ open: false, x: 0, y: 0 })

const fabLinkTip = computed<string>(() => {
  const links = activeQuestion.value?.links ?? []
  if (links.length > 1) return `共 ${links.length} 处关联原文`
  const only = links[0]
  return only ? `回到原文：${linkLabel(only)}` : '回到原文'
})

const linkMenuItems = computed<ContextMenuItem[]>(() =>
  (activeQuestion.value?.links ?? []).map((link) => ({
    key: `${link.document_id}:${link.section_anchor}`,
    label: link.document_deleted ? `${linkLabel(link)}（原文已删除）` : linkLabel(link),
  })),
)

function openLink(link: { document_id: number; category_id: number; section_anchor: string }): void {
  emit('open-document', {
    documentId: link.document_id,
    categoryId: link.category_id,
    anchor: link.section_anchor,
  })
}

/** 单处直接跳原文；多处才开菜单，避免为了一个链接多一次点击。 */
function onFabLink(event: MouseEvent): void {
  const links = activeQuestion.value?.links ?? []
  if (links.length === 1) {
    const only = links[0]
    if (only && !only.document_deleted) openLink(only)
    return
  }
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  linkMenu.value = { open: true, x: Math.max(8, rect.right - 240), y: rect.bottom + 6 }
}

function chooseLink(key: string): void {
  linkMenu.value.open = false
  const link = activeQuestion.value?.links.find((item) => `${item.document_id}:${item.section_anchor}` === key)
  if (link && !link.document_deleted) openLink(link)
}

/** 复制菜单：两种输出共用「题干 + 选项」口径，不含答案与解析。 */
const copyMenu = reactive({ open: false, x: 0, y: 0 })
/** 图片生成是异步的：生成期间禁用复制入口，避免连点叠加多次截图。 */
const copyingImage = ref(false)

const COPY_MENU_ITEMS: ContextMenuItem[] = [
  { key: 'markdown', label: '复制 Markdown' },
  { key: 'image', label: '复制为图片' },
]

function openCopyMenu(event: MouseEvent): void {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  copyMenu.x = Math.max(8, rect.right - 160)
  copyMenu.y = rect.bottom + 6
  copyMenu.open = true
}

async function chooseCopy(key: string): Promise<void> {
  copyMenu.open = false
  const question = activeQuestion.value
  if (!question) return
  if (key === 'markdown') {
    try {
      await navigator.clipboard.writeText(buildQuestionMarkdown(question))
      pushToast({ message: '已复制题目 Markdown', duration: 1800 })
    } catch {
      pushToast({ message: '复制失败，请检查浏览器剪贴板权限', duration: 2600 })
    }
    return
  }
  if (key === 'image' && !copyingImage.value) {
    copyingImage.value = true
    try {
      await copyQuestionImage(question)
      pushToast({ message: '已复制题目图片', duration: 1800 })
    } catch (cause) {
      pushToast({ message: messageOf(cause, '复制图片失败，请重试'), duration: 2600 })
    } finally {
      copyingImage.value = false
    }
  }
}

function filterLabel(): string {
  if (filter.categoryId === null) return '全部题目'
  return categories.value.find((item) => item.id === filter.categoryId)?.name ?? '全部题目'
}

/** 单选点选即判：本轮交给 useQuizRun（判过不重判），浏览态就地记两个本地状态。 */
function chooseOption(key: string): void {
  if (quiz.active.value) {
    quiz.choose(key)
    return
  }
  if (!activeIsChoice.value) return
  localChosen.value = key
  localRevealed.value = true
}

function toggleAnswer(): void {
  if (quiz.active.value) {
    quiz.toggleReveal()
    return
  }
  localRevealed.value = !localRevealed.value
}

/** 调整当前题重要性：服务端原子 ±1，界面数值以返回结果为准；失败只提示。 */
async function bump(delta: 1 | -1): Promise<void> {
  if (!current.value) return
  const ok = await bank.bumpImportance(current.value.id, delta)
  if (!ok) pushToast({ message: error.value || '重要性调整失败', duration: 2600 })
}

async function openQuestion(id: number): Promise<void> {
  await bank.select(id)
  mobilePane.value = 'reader'
}

/** 上一题 / 下一题：浏览态交给题库状态（页内移动 + 到边界翻页），本轮态只在本轮序列内移动。 */
async function move(step: -1 | 1): Promise<void> {
  if (quiz.active.value) {
    quiz.move(step)
    return
  }
  await bank.step(step)
}

/** 方向键切题：与底栏按钮同一入口；输入中、弹窗浮层、加载中或结算卡在场时不接管。 */
function handleKeydown(event: KeyboardEvent): void {
  // 长按连发不重复切题，避免并发请求乱序
  if (event.defaultPrevented || event.repeat || event.metaKey || event.ctrlKey || event.altKey) return
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
  const target = event.target as HTMLElement | null
  if (
    target &&
    (target.tagName === 'INPUT' ||
      target.tagName === 'TEXTAREA' ||
      target.tagName === 'SELECT' ||
      target.isContentEditable)
  ) {
    return
  }
  if (loading.value || quizLoading.value) return
  if (dialogOpen.value || quizSetupOpen.value || copyMenu.open || linkMenu.open || quizShowSummary.value) return
  // 锚定浮层（筛选弹层、下拉菜单）与回收站抽屉、确认框等模态都归它们自己处理
  if (hasOpenLayer() || document.querySelector('[aria-modal="true"]')) return
  event.preventDefault()
  void move(event.key === 'ArrowRight' ? 1 : -1)
}

/** 打开出题设置：范围默认带入题库当前的知识库 / 文档筛选，可在弹窗里改选。 */
function openQuiz(): void {
  quiz.openSetup({ categoryId: filter.categoryId, documentId: filter.documentId })
}

/** 开始一轮：抽题成功后窄屏切到作答视图，桌面直接替换右栏。 */
async function startQuiz(): Promise<void> {
  await quiz.start()
  if (quiz.active.value) mobilePane.value = 'reader'
  if (quiz.error.value) pushToast({ message: quiz.error.value, duration: 2600 })
}

/**
 * 出题导出：按弹窗当前的范围 / 题量 / 题型 / 加权另抽一套题生成文件下载，不进入本轮。
 * 空结果不生成文件，用轻提示说明；Word 与 PDF 生成均为异步。
 */
async function exportQuestions(format: 'pdf' | 'word', withAnswer: boolean): Promise<void> {
  if (exporting.value) return
  exporting.value = format
  try {
    const items = await quiz.drawRound()
    if (!items.length) {
      pushToast({ message: '所选范围下没有可出的题目', duration: 2600 })
      return
    }
    if (format === 'word') await exportQuizWord(items, withAnswer)
    else await exportQuizPdf(items, withAnswer)
    pushToast({ message: `已导出${format === 'pdf' ? ' PDF' : ' Word'}，共 ${items.length} 题`, duration: 1800 })
  } catch (cause) {
    pushToast({ message: messageOf(cause, '导出失败'), duration: 2800 })
  } finally {
    exporting.value = null
  }
}

/** 退出本轮：清空作答回浏览态；未交卷也直接丢弃，不留半轮状态。 */
function exitQuiz(): void {
  quiz.exit()
  mobilePane.value = 'list'
}

/** 交卷：定格用时后右栏换成结算卡；结算里可再出一轮或回题库。 */
function submitQuiz(): void {
  quiz.finish()
}

/** 结算页「再出一轮」：设置与范围不动，只换种子重抽；加载中禁用避免并发。 */
async function rerollQuiz(): Promise<void> {
  quiz.reviewing.value = false
  await startQuiz()
}

function openCreate(): void {
  editing.value = false
  dialogError.value = null
  dialogOpen.value = true
}

function openEdit(): void {
  if (!current.value) return
  editing.value = true
  dialogError.value = null
  dialogOpen.value = true
}

async function save(payload: QuestionPayload, id: number | undefined): Promise<void> {
  dialogSaving.value = true
  dialogError.value = null
  const ok = await bank.save(payload, id)
  dialogSaving.value = false
  if (!ok) {
    dialogError.value = error.value || '保存失败'
    return
  }
  dialogOpen.value = false
  pushToast({ message: id === undefined ? '题目已创建' : '题目已更新', duration: 1800 })
}

async function removeCurrent(): Promise<void> {
  const question = current.value
  if (!question) return
  const confirmed = await requestConfirm({
    title: '删除这道题？',
    description: '题目与其关联会一并移除，不可恢复。',
    confirmLabel: '删除题目',
    danger: true,
  })
  if (!confirmed) return
  const ok = await bank.remove(question.id)
  if (!ok) {
    pushToast({ message: error.value || '删除失败', duration: 2600 })
    return
  }
  pushToast({ message: '题目已删除', duration: 1800 })
}

/** 归档题是「原文都在回收站」的残留：要么去回收站恢复原文，要么整体清理。
 *  清理走服务端批量删除——列表已分页，本地只有当前页，按页面条目删会漏掉其余归档题。 */
async function cleanArchived(): Promise<void> {
  const pending = archiveCount.value
  if (!pending || cleaning.value) return
  const confirmed = await requestConfirm({
    title: `彻底删除全部 ${pending} 道归档题？`,
    description: '归档题的关联原文都在回收站。删除后题目与关联一并移除，无法恢复；若想保留，先去回收站恢复原文。',
    confirmLabel: '全部删除',
    danger: true,
  })
  if (!confirmed) return
  cleaning.value = true
  const removed = await bank.removeArchived()
  cleaning.value = false
  if (removed !== pending) {
    pushToast({ message: error.value || `已删除 ${removed} / ${pending} 道`, duration: 2600 })
    return
  }
  pushToast({ message: `已清理 ${removed} 道归档题`, duration: 2000 })
}

/** 关键词做 300ms 防抖，避免每次按键都打一次列表查询。 */
let keywordTimer = 0
watch(keyword, (value) => {
  window.clearTimeout(keywordTimer)
  keywordTimer = window.setTimeout(() => { void bank.setKeyword(value) }, 300)
})

watch(() => props.focus?.token, async () => {
  if (!props.focus) return
  await bank.select(props.focus.id)
  mobilePane.value = 'reader'
})

onMounted(async () => {
  document.addEventListener('keydown', handleKeydown)
  await bank.loadCategories()
  await bank.load()
  // 入口计数与列表并行：不阻塞首屏，也不改当前选中题
  void bank.refreshArchiveCount()
  if (props.focus) {
    await bank.select(props.focus.id)
    mobilePane.value = 'reader'
  }
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <div class="qm-qb" :data-mobile-pane="mobilePane">
    <!-- 工具条：浏览态是筛选 + 搜索 + 出题；本轮态整体换成进度与退出，筛选与搜索收起——
         本轮题目已由筛选抽定，再改筛选只会让「本轮」与列表对不上。 -->
    <div class="qm-qb-bar">
      <div v-if="quizActive" class="qm-qb-runbar">
        <span class="qm-qb-run-count">
          <template v-if="quizFinished">本轮已结束</template>
          <template v-else>本轮 <b>{{ quizIndex + 1 }}</b> / {{ quizItems.length }}</template>
        </span>
        <div class="qm-qb-run-track" aria-hidden="true">
          <i :style="{ width: `${quizProgress}%` }"></i>
        </div>
        <span class="qm-qb-run-answered">已完成 {{ quizResult.answered }}</span>
        <span class="qm-qb-run-flag">{{ quizSetup.weighted ? '按重要性加权' : '等概率' }}</span>
        <QmButton @click="exitQuiz">{{ quizFinished ? '回到题库' : '退出本轮' }}</QmButton>
      </div>
      <template v-else>
        <QmFilterPopover v-if="!filter.archived" :active-count="activeFilterCount">
          <div class="qm-qb-filters">
            <QmSelect
              :model-value="filter.categoryId"
              :options="categoryFilterOptions"
              aria-label="按知识库筛选"
              @update:model-value="(value) => bank.pickCategory(value as number | null)"
            />
            <QmSelect
              :model-value="filter.documentId"
              :options="documentFilterOptions"
              aria-label="按文档筛选"
              :disabled="filter.categoryId === null"
              searchable
              search-placeholder="搜索文档标题"
              @update:model-value="(value) => bank.pickDocument(value as number | null)"
            />
            <QmTreeSelect
              :model-value="filter.sectionAnchor ?? ''"
              :headings="headings"
              :source-label="filterDocumentTitle"
              whole-label="全部小标题"
              aria-label="按小标题筛选"
              :disabled="filter.documentId === null"
              @update:model-value="(value) => bank.pickSection((value as string) || null)"
            />
          </div>
        </QmFilterPopover>
        <QmSegmented
          v-if="!filter.archived"
          :model-value="filter.type ?? 'all'"
          :options="QUESTION_TYPE_SEG_OPTIONS"
          mode="radio"
          label="按题型筛选"
          class="qm-qb-types"
          density="compact"
          fit="content"
          @update:model-value="(value) => bank.setType(value === 'all' ? null : value)"
        />
        <button
          v-if="!filter.archived"
          type="button"
          class="qm-qb-search-toggle"
          :aria-expanded="searchOpen"
          aria-label="搜索题干"
          @click="searchOpen = !searchOpen"
        >
          <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
            <circle cx="7" cy="7" r="4.2" />
            <path d="M10.3 10.3 14 14" />
          </svg>
        </button>
        <input
          v-if="!filter.archived"
          v-model="keyword"
          class="qm-input qm-qb-search"
          :class="{ 'is-open': searchOpen }"
          type="search"
          placeholder="搜索题干"
        />
        <span class="qm-qb-spacer"></span>
        <span class="qm-qb-count">{{ total }} 题</span>
        <!-- 出题是题库内的动作，不另开 Tab：按弹窗选定的知识库 / 文档范围抽一轮，交卷后退回同一屏 -->
        <QmButton v-if="!filter.archived" @click="openQuiz">
          <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M3 5h2.2l6.6 6H15M3 11h2.2l6.6-6H15" />
            <path d="M13.2 3.2 15 5l-1.8 1.8M13.2 9.2 15 11l-1.8 1.8" />
          </svg>
          出题
        </QmButton>
      </template>
    </div>

    <section class="qm-qb-list" aria-label="题目列表">
      <!-- 本轮态：左栏换成本轮清单，状态点标对 / 错 / 已展开；点条目只在本轮序列内跳转 -->
      <template v-if="quizActive">
        <div class="qm-qb-head">
          <h1>本轮题目</h1>
          <span class="qm-qb-count">已答 {{ quizResult.answered }} / {{ quizItems.length }}</span>
        </div>
        <div class="qm-qb-items">
          <button
            v-for="(item, index) in quizItems"
            :key="item.id"
            type="button"
            class="qm-qb-item"
            :class="{ active: index === quizIndex }"
            @click="reviewQuestion(index)"
          >
            <span class="qm-qb-item-top">
              <span class="qm-qb-item-id" style="margin-left: 0; margin-right: 2px">{{ String(index + 1).padStart(2, '0') }}</span>
              <span class="qm-qb-badge" :data-type="item.type">{{ TYPE_LABEL[item.type] }}</span>
              <span
                class="qm-qb-item-state"
                :class="quizStateOf(item).cls"
                :aria-label="quizStateOf(item).cls === 'ok' ? '回答正确' : quizStateOf(item).cls === 'no' ? '回答错误' : quizStateOf(item).cls === 'done' ? '已展开答案' : '未作答'"
              >{{ quizStateOf(item).mark }}</span>
            </span>
            <span class="qm-qb-item-stem">{{ plainExcerpt(item.stem) }}</span>
            <span class="qm-qb-item-meta">
              <span>重要性 {{ item.importance }}</span>
              <span>·</span>
              <span>权重 {{ quizWeight(item.importance) }}</span>
            </span>
          </button>
        </div>
        <div class="qm-qb-foot">
          <span class="qm-qb-foot-text">点条目跳题，已答状态保留</span>
        </div>
      </template>

      <template v-else>
        <div class="qm-qb-head">
          <h1>{{ filter.archived ? '归档待删除' : filterLabel() }}</h1>
          <!-- 排序入口：点击直接翻转升 / 降；乱序已由「出题」承接 -->
          <button
            type="button"
            class="qm-qb-sort"
            :data-order="filter.order"
            :aria-label="sortHint"
            @click="toggleOrder"
          >
            <svg class="qm-qb-sort-icon" viewBox="0 0 16 16" aria-hidden="true">
              <path :d="filter.order === 'asc' ? 'M8 12.5V3.5M4.5 7 8 3.5 11.5 7' : 'M8 3.5v9M4.5 9 8 12.5 11.5 9'" />
            </svg>
            <span class="qm-qb-sort-label">{{ sortLabel }}</span>
          </button>
          <button
            type="button"
            class="qm-qb-scope"
            :class="{ active: filter.archived }"
            :aria-pressed="filter.archived"
            @click="bank.setArchived(!filter.archived)"
          >归档{{ archiveCount ? ` ${archiveCount}` : '' }}</button>
          <QmButton v-if="filter.archived" variant="danger" :disabled="!archiveCount || cleaning" :loading="cleaning" @click="cleanArchived">
            全部删除
          </QmButton>
          <QmButton v-else @click="openCreate">＋ 新建</QmButton>
        </div>

        <div class="qm-qb-items" :aria-busy="loading">
          <button
            v-for="item in questions"
            :key="item.id"
            type="button"
            class="qm-qb-item"
            :class="{ active: item.id === current?.id }"
            @click="openQuestion(item.id)"
          >
            <span class="qm-qb-item-top">
              <span class="qm-qb-badge" :data-type="item.type">{{ TYPE_LABEL[item.type] }}</span>
              <span v-if="item.archived_at" class="qm-qb-badge archived">归档待删除</span>
              <span v-if="item.links.length" class="qm-qb-item-link">{{ linkLabel(item.links[0]) }}</span>
              <span v-else class="qm-qb-badge unlinked">未关联</span>
              <span class="qm-qb-item-id">#{{ item.id }}</span>
            </span>
            <span class="qm-qb-item-stem">{{ plainExcerpt(item.stem) }}</span>
            <span class="qm-qb-item-meta">
              <span>{{ item.category_name || '未分类' }}</span>
              <span>·</span>
              <span>{{ relativeTime(item.updated_at) }}</span>
            </span>
          </button>
          <p v-if="!questions.length && !loading" class="qm-qb-empty">
            {{ filter.archived ? '没有归档待删除的题目' : filter.categoryId === null ? '还没有题目，点右上角「＋ 新建」或用 JSON 录入' : '当前筛选下没有题目' }}
          </p>
        </div>

        <!-- 底栏用 div 而非 p：分页条是 nav，段落只允许 phrasing content，嵌进去会被浏览器提前闭合 -->
        <div class="qm-qb-foot">
          <span v-if="error" class="qm-error-inline" role="alert">{{ error }}</span>
          <span v-else class="qm-qb-foot-text">{{ loading ? '加载中…' : `第 ${currentNumber} / ${total} 题` }}</span>
          <!-- 分页：只切页不改筛选，翻页后当前题不在新页即落到该页首条 -->
          <QmPagination :page="page" :total="pageCount" @update:page="bank.goPage" />
        </div>
      </template>
    </section>

    <article class="qm-qb-reader" aria-label="题目详情">
      <!-- 结算：内联在作答区，左栏本轮清单保留，便于回看刚答过什么 -->
      <div v-if="quizShowSummary" class="qm-qb-reader-body">
        <div class="qm-qb-col qm-qb-summary">
          <h2>本轮结束</h2>
          <p class="qm-qb-summary-lede">{{ quizScopeLabel }} · 抽 {{ quizResult.total }} 题 · 用时 {{ quizElapsed }}</p>
          <dl class="qm-qb-summary-grid">
            <div>
              <dt>单选答对</dt>
              <dd class="ok">{{ quizResult.right }}</dd>
            </div>
            <div>
              <dt>单选答错</dt>
              <dd :class="{ no: quizResult.wrong > 0 }">{{ quizResult.wrong }}</dd>
            </div>
            <div>
              <dt>主观题自评</dt>
              <dd>{{ quizResult.subjective }}</dd>
            </div>
          </dl>
          <p class="qm-qb-summary-note">主观题不自动判分；本轮答案与得分不写入数据库。</p>
          <div class="qm-qb-summary-actions">
            <QmButton variant="primary" size="md" :loading="quizLoading" @click="rerollQuiz">再出一轮</QmButton>
            <QmButton size="md" @click="exitQuiz">回到题库</QmButton>
            <QmButton size="md" variant="text" @click="quiz.review()">回看本轮题目</QmButton>
          </div>
        </div>
      </div>

      <template v-else-if="activeQuestion">
        <!-- 题头并入正文：常驻只留序号与题型，分类、关联、重要性、复制、编辑、删除收进右上悬浮簇 -->
        <div v-if="!quizActive" class="qm-qb-fab" role="group" aria-label="题目信息与操作">
          <button
            v-if="activeQuestion.links.length"
            type="button"
            class="qm-qb-fab-link"
            :aria-label="fabLinkTip"
            @click="onFabLink"
          >
            <svg class="qm-qb-link-icon" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M6 3h7v7M13 3 4.5 11.5" />
            </svg>
            <span v-if="activeQuestion.links.length > 1" class="qm-qb-fab-count">{{ activeQuestion.links.length }}</span>
          </button>
          <div class="qm-qb-importance" role="group" aria-label="题目重要性">
            <button type="button" class="qm-qb-step" aria-label="降低重要性" @click="bump(-1)">−</button>
            <span class="qm-qb-importance-value">{{ activeQuestion.importance }}</span>
            <button type="button" class="qm-qb-step" aria-label="提高重要性" @click="bump(1)">＋</button>
          </div>
          <button
            type="button"
            class="qm-mini"
            :aria-label="copyingImage ? '正在生成题目图片' : '复制题目'"
            aria-haspopup="menu"
            :aria-expanded="copyMenu.open"
            :disabled="copyingImage"
            @click="openCopyMenu"
          >{{ copyingImage ? '生成中' : '复制' }}</button>
          <button type="button" class="qm-mini" @click="openEdit">编辑</button>
          <button type="button" class="qm-mini danger" @click="removeCurrent">删除</button>
        </div>
        <div v-else class="qm-qb-fab is-readonly" aria-label="本题抽题权重">
          重要性 <b>{{ activeQuestion.importance }}</b>
          <span class="qm-qb-weight-sep">·</span>
          权重 <b>{{ quizWeight(activeQuestion.importance) }}</b>
          <button
            type="button"
            class="qm-mini"
            :aria-label="copyingImage ? '正在生成题目图片' : '复制题目'"
            aria-haspopup="menu"
            :aria-expanded="copyMenu.open"
            :disabled="copyingImage"
            @click="openCopyMenu"
          >{{ copyingImage ? '生成中' : '复制' }}</button>
        </div>

        <div class="qm-qb-reader-body">
          <div class="qm-qb-col">
            <!-- 序号与题型贴在题干上方：阅读动线的起点就是这两项，不再占一整条题头 -->
            <div class="qm-qb-tagline">
              <button v-if="!quizActive" type="button" class="qm-qb-back" aria-label="返回题目列表" @click="mobilePane = 'list'">
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M10 3.5L5.5 8 10 12.5" />
                </svg>
                <span>列表</span>
              </button>
              <span class="qm-qb-id">#{{ activeQuestion.id }}</span>
              <span class="qm-qb-badge" :data-type="activeQuestion.type">{{ TYPE_LABEL[activeQuestion.type] }}</span>
              <span v-if="activeQuestion.category_name" class="qm-qb-tagline-cat">{{ activeQuestion.category_name }}</span>
            </div>
            <p v-if="!quizActive && activeQuestion.archived_at" class="qm-qb-archived-note">
              关联原文已进入回收站，题目已归档待删除；恢复原文后会自动回到题库。
              <button type="button" class="qm-mini" @click="emit('open-trash')">去回收站恢复原文</button>
              <button type="button" class="qm-mini danger" @click="removeCurrent">删除题目</button>
            </p>
            <div class="qm-qb-stem" v-html="renderMarkdown(activeQuestion.stem)"></div>

            <div v-if="activeIsChoice" class="qm-qb-options">
              <button
                v-for="option in activeQuestion.options"
                :key="option.key"
                type="button"
                class="qm-qb-option"
                :class="{
                  chosen: activeChosen === option.key,
                  right: activeShowAnswer && option.key === activeQuestion.answer,
                  wrong: activeShowAnswer && activeChosen === option.key && option.key !== activeQuestion.answer,
                }"
                @click="chooseOption(option.key)"
              >
                <span class="qm-qb-option-key">{{ option.key }}</span>
                <span class="qm-qb-option-body" v-html="renderMarkdown(option.content)"></span>
                <span v-if="activeShowAnswer && option.key === activeQuestion.answer" class="qm-qb-option-mark">✓</span>
                <span v-else-if="activeShowAnswer && activeChosen === option.key" class="qm-qb-option-mark">✕</span>
              </button>
            </div>

            <p v-if="activeIsChoice && activeChosen !== null" class="qm-qb-result" :class="activeCorrect ? 'ok' : 'no'">
              {{ activeCorrect ? '回答正确' : `回答错误，正确答案是 ${activeQuestion.answer}` }}
            </p>

            <div v-if="activeShowAnswer" class="qm-qb-answer">
              <h3>{{ activeIsChoice ? '解析' : '参考答案' }}</h3>
              <div v-if="!activeIsChoice" class="qm-qb-prose" v-html="renderMarkdown(activeQuestion.answer)"></div>
              <div v-if="activeQuestion.analysis" class="qm-qb-analysis" v-html="renderMarkdown(activeQuestion.analysis)"></div>
            </div>
            <button v-else type="button" class="qm-qb-reveal" @click="toggleAnswer">
              <strong>先自己想一遍</strong>
              <span>再展开参考答案与解析</span>
            </button>
          </div>
        </div>

        <div class="qm-qb-reader-foot">
          <div class="qm-qb-col">
            <QmButton icon-only aria-label="上一题" :disabled="activeFirst" @click="move(-1)">
              <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 10l4-4 4 4" />
              </svg>
            </QmButton>
            <QmButton icon-only aria-label="下一题" :disabled="activeLast" @click="move(1)">
              <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 6l4 4 4-4" />
              </svg>
            </QmButton>
            <span class="qm-qb-counter">{{ activeNumber }} / {{ activeTotal }}</span>
            <span class="qm-qb-spacer"></span>
            <QmButton v-if="quizActive && quizFinished" @click="quiz.backToSummary()">回到结算</QmButton>
            <QmButton v-else-if="quizActive" variant="primary" @click="submitQuiz">交卷并看结果</QmButton>
            <QmButton v-else @click="toggleAnswer">{{ activeShowAnswer ? '收起答案' : '显示答案' }}</QmButton>
          </div>
        </div>
      </template>
      <p v-else class="qm-qb-empty">左侧选择一道题开始</p>
    </article>

    <!-- 复制菜单：题干与选项两种格式二选一 -->
    <ContextMenu
      :open="copyMenu.open"
      :x="copyMenu.x"
      :y="copyMenu.y"
      :items="COPY_MENU_ITEMS"
      @select="chooseCopy"
      @close="copyMenu.open = false"
    />

    <!-- 多处关联时才出现：悬浮簇里只有一个「↗」的位置 -->
    <ContextMenu
      :open="linkMenu.open"
      :x="linkMenu.x"
      :y="linkMenu.y"
      :items="linkMenuItems"
      @select="chooseLink"
      @close="linkMenu.open = false"
    />

    <QuestionDialog
      v-if="dialogOpen"
      :question="editing ? current : null"
      :categories="categories"
      :saving="dialogSaving"
      :error="dialogError"
      @submit="save"
      @close="dialogOpen = false"
    />

    <QuizSetupDialog
      v-if="quizSetupOpen"
      :count="quizSetup.count"
      :types="quizSetup.types"
      :weighted="quizSetup.weighted"
      :category-id="quizScope.categoryId"
      :document-id="quizScope.documentId"
      :category-options="categoryFilterOptions"
      :document-options="quizDocumentOptions"
      :available="quizScopeAvailable"
      :with-answer="exportWithAnswer"
      :exporting="exporting"
      :loading="quizLoading"
      :error="quizError"
      @update:count="quizSetup.count = $event"
      @update:types="quizSetup.types = $event"
      @update:weighted="quizSetup.weighted = $event"
      @update:category-id="quiz.setScopeCategory"
      @update:document-id="quiz.setScopeDocument"
      @update:with-answer="exportWithAnswer = $event"
      @export="exportQuestions"
      @start="startQuiz"
      @close="quiz.closeSetup()"
    />
  </div>
</template>
