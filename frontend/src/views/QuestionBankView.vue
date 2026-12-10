<!-- 题库视图：桌面端工具条横跨两列，其下左侧 288px 题目列表、右侧作答区按 760 版心居中，三级筛选收进工具条的锚定 Popover；列表分页（默认 50 条 / 页），底栏左侧「第 x / y 题」按跨页连续位次计、右侧分页条只给上/下页与页读数；上一题 / 下一题到页边界自动翻页；排序入口在列表表头的菜单里（升 / 降 / 乱序直接选定），乱序只打散当前筛选结果；≤ 760px 切换为列表与作答两段式全屏视图，工具条压成单行（筛选图标化、搜索折叠为开关、题量让位给列表底部计数）；单选即时判对错，主观题先展开再对照；题头带重要性 ±1 步进器。 -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import ContextMenu from '../components/ContextMenu.vue'
import type { ContextMenuItem } from '../components/ContextMenu.vue'
import QuestionDialog from '../components/QuestionDialog.vue'
import QmButton from '../components/QmButton.vue'
import QmFilterPopover from '../components/QmFilterPopover.vue'
import QmPagination from '../components/QmPagination.vue'
import QmTooltip from '../components/QmTooltip.vue'
import QmSelect from '../components/QmSelect.vue'
import QmTreeSelect from '../components/QmTreeSelect.vue'
import type { QuestionPayload } from '../api/questions'
import type { QuestionType } from '../api/types'
import { requestConfirm } from '../composables/useConfirm'
import { pushToast } from '../composables/useToast'
import { PAGE_SIZE, useQuestionBank } from '../composables/useQuestionBank'
import type { SortMode } from '../composables/useQuestionBank'
import { renderMarkdown } from '../utils/markdown'
import { relativeTime } from '../utils/format'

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

const TYPE_LABEL: Record<QuestionType, string> = {
  single_choice: '单选',
  short_answer: '简答',
  concept_derivation: '概念/推导',
}

/** 作答状态按题重置：换题即清空选择与展开状态；移动端默认停留在列表，深链直达时进入作答视图。 */
const chosen = ref<string | null>(null)
const revealed = ref(false)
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

/** 排序可选项：菜单直接指定目标态，short 供表头入口显示，label 供菜单与读屏使用。 */
const SORT_OPTIONS: { value: SortMode; label: string; short: string }[] = [
  { value: 'desc', label: '序号降序', short: '降序' },
  { value: 'asc', label: '序号升序', short: '升序' },
  { value: 'random', label: '乱序', short: '乱序' },
]

/** 表头入口的当前态文案：乱序要一眼可辨，其余用方向词。 */
const sortLabel = computed<string>(
  () => SORT_OPTIONS.find((item) => item.value === filter.order)?.short ?? '降序',
)

/** 排序入口的读屏说明：说清当前态与可切到哪些态，不只依赖图标方向。 */
const sortHint = computed<string>(() => `当前${sortLabel.value}，可选择其他排序方式`)

/** 排序入口的菜单：以入口左下角为锚点，定位与关闭复用 ContextMenu。 */
const sortMenu = reactive({ open: false, x: 0, y: 0 })

const sortMenuItems = computed<ContextMenuItem[]>(() =>
  SORT_OPTIONS.map((item) => ({
    key: item.value,
    label: item.label,
    checked: item.value === filter.order,
  })),
)

function openSortMenu(event: MouseEvent): void {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  sortMenu.x = rect.left
  sortMenu.y = rect.bottom + 6
  sortMenu.open = true
}

/** 选态即生效：setOrder 收目标态，乱序会重洗一轮并回第 1 页。 */
function chooseOrder(key: string): void {
  sortMenu.open = false
  if (key === 'asc' || key === 'desc' || key === 'random') void bank.setOrder(key)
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

const isChoice = computed<boolean>(() => current.value?.type === 'single_choice')
const showAnswer = computed<boolean>(() => revealed.value || (isChoice.value && chosen.value !== null))
const isCorrect = computed<boolean>(() => chosen.value !== null && chosen.value === current.value?.answer)

watch(current, (value) => {
  chosen.value = null
  revealed.value = false
  if (!value) mobilePane.value = 'list'
})

/** 关联标签：有小标题时显示到小节，整篇文档时标注「整篇」；已删文档只展示不跳转。 */
function linkLabel(link: { document_title: string; section_title: string }): string {
  return link.section_title ? `${link.document_title} › ${link.section_title}` : `${link.document_title} · 整篇`
}

function filterLabel(): string {
  if (filter.categoryId === null) return '全部题目'
  return categories.value.find((item) => item.id === filter.categoryId)?.name ?? '全部题目'
}

function choose(key: string): void {
  if (!isChoice.value) return
  chosen.value = key
  revealed.value = true
}

function toggleAnswer(): void {
  revealed.value = !revealed.value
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

/** 上一题 / 下一题交给题库状态：页内移动，到页边界自动翻页，跨页行为只在一处实现。 */
async function move(step: -1 | 1): Promise<void> {
  await bank.step(step)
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
  await bank.loadCategories()
  await bank.load()
  // 入口计数与列表并行：不阻塞首屏，也不改当前选中题
  void bank.refreshArchiveCount()
  if (props.focus) {
    await bank.select(props.focus.id)
    mobilePane.value = 'reader'
  }
})
</script>

<template>
  <div class="qm-qb" :data-mobile-pane="mobilePane">
    <!-- 工具条：三级筛选收进锚定 Popover，题型与搜索常驻，题量靠右；排序入口在左侧列表表头。
         归档题的三级筛选与题型恒为空，直接收起触发器、题型与搜索，只留题量 -->
    <div class="qm-qb-bar">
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
      <div v-if="!filter.archived" class="qm-seg qm-qb-types" role="group" aria-label="按题型筛选">
        <button type="button" class="qm-seg-item" :class="{ active: filter.type === null }" @click="bank.setType(null)">全部</button>
        <button type="button" class="qm-seg-item" :class="{ active: filter.type === 'single_choice' }" @click="bank.setType('single_choice')">单选</button>
        <button type="button" class="qm-seg-item" :class="{ active: filter.type === 'short_answer' }" @click="bank.setType('short_answer')">简答</button>
        <button type="button" class="qm-seg-item" :class="{ active: filter.type === 'concept_derivation' }" @click="bank.setType('concept_derivation')">概念/推导</button>
      </div>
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
    </div>

    <section class="qm-qb-list" aria-label="题目列表">
      <div class="qm-qb-head">
        <h1>{{ filter.archived ? '归档待删除' : filterLabel() }}</h1>
        <!-- 排序入口：与列表、上一题 / 下一题同源，不改变筛选范围；菜单三项直接选定，省掉三态循环 -->
        <button
          type="button"
          class="qm-qb-sort"
          :data-order="filter.order"
          :aria-label="sortHint"
          aria-haspopup="menu"
          :aria-expanded="sortMenu.open"
          @click="openSortMenu"
        >
          <svg v-if="filter.order === 'random'" class="qm-qb-sort-icon" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M3 5h2.2l6.6 6H15M3 11h2.2l6.6-6H15" />
            <path d="M13.2 3.2 15 5l-1.8 1.8M13.2 9.2 15 11l-1.8 1.8" />
          </svg>
          <svg v-else class="qm-qb-sort-icon" viewBox="0 0 16 16" aria-hidden="true">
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
          <span class="qm-qb-item-stem">{{ item.stem }}</span>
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
    </section>

    <article class="qm-qb-reader" aria-label="题目详情">
      <template v-if="current">
        <div class="qm-qb-reader-head">
          <div class="qm-qb-col qm-qb-head-main">
            <button type="button" class="qm-qb-back" aria-label="返回题目列表" @click="mobilePane = 'list'">
              <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M10 3.5L5.5 8 10 12.5" />
              </svg>
              <span>列表</span>
            </button>
            <span class="qm-qb-badge" :data-type="current.type">{{ TYPE_LABEL[current.type] }}</span>
            <span class="qm-qb-id">#{{ current.id }}</span>
            <span class="qm-qb-meta-item">{{ current.category_name || '未分类' }}</span>
            <!-- 重要性步进器：题头唯一入口，±1 由服务端原子加减，不设上下限 -->
            <div class="qm-qb-importance" role="group" aria-label="题目重要性">
              <span class="qm-qb-importance-label">重要性</span>
              <button type="button" class="qm-qb-step" aria-label="降低重要性" @click="bump(-1)">−</button>
              <span class="qm-qb-importance-value">{{ current.importance }}</span>
              <button type="button" class="qm-qb-step" aria-label="提高重要性" @click="bump(1)">＋</button>
            </div>
            <span class="qm-qb-spacer"></span>
            <div class="qm-qb-actions">
              <button type="button" class="qm-mini" @click="openEdit">编辑</button>
              <button type="button" class="qm-mini danger" @click="removeCurrent">删除</button>
            </div>
          </div>
          <div v-if="current.links.length" class="qm-qb-col qm-qb-links">
            <span class="qm-qb-links-label">关联位置</span>
            <QmTooltip
              v-for="link in current.links"
              :key="`${link.document_id}-${link.section_anchor}`"
              :text="link.document_deleted ? '原文已在回收站' : '回到原文'"
            >
              <button
                type="button"
                class="qm-qb-link"
                :disabled="link.document_deleted"
                @click="emit('open-document', { documentId: link.document_id, categoryId: link.category_id, anchor: link.section_anchor })"
              >
                <svg class="qm-qb-link-icon" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M6 3h7v7M13 3 4.5 11.5" />
                </svg>
                <span class="qm-qb-link-text">{{ linkLabel(link) }}</span>
              </button>
            </QmTooltip>
          </div>
        </div>

        <div class="qm-qb-reader-body">
          <div class="qm-qb-col">
            <p v-if="current.archived_at" class="qm-qb-archived-note">
              关联原文已进入回收站，题目已归档待删除；恢复原文后会自动回到题库。
              <button type="button" class="qm-mini" @click="emit('open-trash')">去回收站恢复原文</button>
              <button type="button" class="qm-mini danger" @click="removeCurrent">删除题目</button>
            </p>
            <div class="qm-qb-stem" v-html="renderMarkdown(current.stem)"></div>

            <div v-if="isChoice" class="qm-qb-options">
              <button
                v-for="option in current.options"
                :key="option.key"
                type="button"
                class="qm-qb-option"
                :class="{
                  chosen: chosen === option.key,
                  right: showAnswer && option.key === current.answer,
                  wrong: showAnswer && chosen === option.key && option.key !== current.answer,
                }"
                @click="choose(option.key)"
              >
                <span class="qm-qb-option-key">{{ option.key }}</span>
                <span class="qm-qb-option-body" v-html="renderMarkdown(option.content)"></span>
                <span v-if="showAnswer && option.key === current.answer" class="qm-qb-option-mark">✓</span>
                <span v-else-if="showAnswer && chosen === option.key" class="qm-qb-option-mark">✕</span>
              </button>
            </div>

            <p v-if="isChoice && chosen !== null" class="qm-qb-result" :class="isCorrect ? 'ok' : 'no'">
              {{ isCorrect ? '回答正确' : `回答错误，正确答案是 ${current.answer}` }}
            </p>

            <div v-if="showAnswer" class="qm-qb-answer">
              <h3>{{ isChoice ? '解析' : '参考答案' }}</h3>
              <div v-if="!isChoice" class="qm-qb-prose" v-html="renderMarkdown(current.answer)"></div>
              <div v-if="current.analysis" class="qm-qb-analysis" v-html="renderMarkdown(current.analysis)"></div>
            </div>
            <button v-else type="button" class="qm-qb-reveal" @click="toggleAnswer">
              <strong>先自己想一遍</strong>
              <span>再展开参考答案与解析</span>
            </button>
          </div>
        </div>

        <div class="qm-qb-reader-foot">
          <div class="qm-qb-col">
            <QmButton icon-only aria-label="上一题" :disabled="atFirstQuestion" @click="move(-1)">
              <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 10l4-4 4 4" />
              </svg>
            </QmButton>
            <QmButton icon-only aria-label="下一题" :disabled="atLastQuestion" @click="move(1)">
              <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 6l4 4 4-4" />
              </svg>
            </QmButton>
            <span class="qm-qb-counter">{{ currentNumber }} / {{ total }}</span>
            <span class="qm-qb-spacer"></span>
            <QmButton @click="toggleAnswer">{{ showAnswer ? '收起答案' : '显示答案' }}</QmButton>
          </div>
        </div>
      </template>
      <p v-else class="qm-qb-empty">左侧选择一道题开始</p>
    </article>

    <ContextMenu
      :open="sortMenu.open"
      :x="sortMenu.x"
      :y="sortMenu.y"
      :items="sortMenuItems"
      @select="chooseOrder"
      @close="sortMenu.open = false"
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
  </div>
</template>
