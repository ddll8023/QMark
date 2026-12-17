<!-- 共享阅读器：独立作品只读展示；书内普通章可编辑，收录项按版本读取，仅允许解除引用；章节与小节可单向软链接作品。
     书籍阅读态采用固定视口高度的横向多栏分页（支持按键、滚轮与触控滑动翻页，支持专注模式及目录/树形大纲筛选定位）；章节目录支持右键单条删除与多选批量删除。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import BookChapterImportDialog from './BookChapterImportDialog.vue'
import ContextMenu, { type ContextMenuItem } from './ContextMenu.vue'
import WorkLinkPicker from './WorkLinkPicker.vue'
import QmButton from './QmButton.vue'
import QmSegmented from './QmSegmented.vue'
import QmTooltip from './QmTooltip.vue'
import {
  createBookChapter,
  deleteBookChapter,
  deleteBookChapters,
  deleteChapterLink,
  fetchBookChapterDetail,
  fetchBookDetail,
  fetchChapterLinks,
  fetchDeletedBookChapters,
  importBookChapters,
  purgeBookChapters,
  restoreBookChapters,
  updateBookChapter,
  type BookChapterDetail,
  type BookChapterLink,
  type BookChapterSummary,
  type BookDetail,
} from '../api/books'
import { isAppError, messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'
import { useMediaQuery } from '../composables/useMediaQuery'
import { pushToast } from '../composables/useToast'
import { createMarkdown } from '../utils/markdown'

/** 与文档预览一致：渲染前剥离小节锚点标记行，锚点只用于标题定位。 */
const ANCHOR_LINE_RE = /^[ \t]*<!--\s*qmark-anchor:[^>]*-->[ \t]*$/gm

interface PageHeading {
  id: string
  level: number
  text: string
  /** 小节锚点；独立作品正文没有锚点。 */
  anchor?: string
}

const props = withDefaults(defineProps<{ bookId?: number; standalone?: string }>(), { bookId: 0 })
const emit = defineEmits<{ work: [id: number] }>()

const book = ref<BookDetail | null>(null)
const chapters = ref<BookChapterSummary[]>([])
const activeChapterId = ref<number | null>(null)
const chapterDetail = ref<BookChapterDetail | null>(null)

const loadingBook = ref(false)
const loadingChapter = ref(false)
const saving = ref(false)
const mode = ref<'read' | 'edit'>('read')
const READER_MODE_OPTIONS: { value: 'read' | 'edit'; label: string; id: string; controls: string }[] = [
  { value: 'read', label: '阅读', id: 'qm-reader-mode-read', controls: 'qm-reader-mode-panel' },
  { value: 'edit', label: '编辑', id: 'qm-reader-mode-edit', controls: 'qm-reader-mode-panel' },
]
/** 窄屏（< 768px）目录默认收起并改为左侧抽屉，中窄屏（< 1024px）大纲默认收起并改为右侧抽屉。 */
const isNarrow = useMediaQuery('(max-width: 767px)')
const isRightDrawer = useMediaQuery('(max-width: 1023px)')
const tocOpen = ref(!isNarrow.value)
const outlineOpen = ref(!isRightDrawer.value)
watch(isNarrow, (narrow) => {
  tocOpen.value = !narrow
})
watch(isRightDrawer, (drawer) => {
  outlineOpen.value = !drawer
})

/** 专注阅读模式：一键同时收起左右栏，再次触发恢复进入前状态。 */
const focusMode = computed(() => !tocOpen.value && !outlineOpen.value)
const preFocusState = ref<{ toc: boolean; outline: boolean } | null>(null)
function toggleFocusMode(): void {
  if (focusMode.value) {
    const prev = preFocusState.value
    tocOpen.value = prev ? prev.toc : !isNarrow.value
    outlineOpen.value = prev ? prev.outline : !isRightDrawer.value
    preFocusState.value = null
  } else {
    preFocusState.value = { toc: tocOpen.value, outline: outlineOpen.value }
    tocOpen.value = false
    outlineOpen.value = false
  }
}

function formatWordCount(n: number): string {
  if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, '')}万`
  return n.toLocaleString('zh-CN')
}

/** 目录与大纲筛选关键词。 */
const chapterQuery = ref('')
const filteredChapters = computed(() => {
  const q = chapterQuery.value.trim().toLowerCase()
  const list = chapters.value.map((chapter, index) => ({ chapter, number: index + 1 }))
  if (!q) return list
  return list.filter(
    ({ chapter, number }) =>
      chapter.title.toLowerCase().includes(q) || String(number).includes(q),
  )
})

const editTitle = ref('')
const editContent = ref('')
/** 章节作品软链接（只作单向跳转）：章级链接显示在章首「另见」行，小节链接附着在正文标题旁。 */
const linking = ref(false)
/** 由右键菜单带入的挂接位置：空串为章级，非空为小节锚点。 */
const linkAnchor = ref('')
const chapterLinks = ref<BookChapterLink[]>([])
const linkMenu = ref<{ open: boolean; x: number; y: number; chapterId: number; anchor: string }>({
  open: false,
  x: 0,
  y: 0,
  chapterId: 0,
  anchor: '',
})
/** 目录项与页内大纲共用右键菜单：目录项按章节类型追加删除/解除收录，并带危险样式。 */
const linkMenuItems = computed<ContextMenuItem[]>(() => {
  const chapter = chapters.value.find((c) => c.id === linkMenu.value.chapterId)
  if (!chapter || linkMenu.value.anchor) return [{ key: 'link', label: '链接作品' }]
  return [
    { key: 'link', label: '链接作品' },
    { key: 'delete', label: chapter.text_id ? '解除收录' : '删除章节', danger: true },
  ]
})
/** 目录面板视图：章节目录或章节回收站（仅普通章软删除记录）。 */
const tocView = ref<'chapters' | 'trash'>('chapters')
/** 多选删除态：勾选目录项后一次提交，退出或切换视图时清空。 */
const selecting = ref(false)
const selectedChapterIds = ref<number[]>([])
const trashChapters = ref<BookChapterSummary[]>([])
const trashLoading = ref(false)
const trashBusy = ref(false)
const trashSelectedIds = ref<number[]>([])
const allSelected = computed(
  () => chapters.value.length > 0 && selectedChapterIds.value.length === chapters.value.length,
)
const allTrashSelected = computed(
  () => trashChapters.value.length > 0 && trashSelectedIds.value.length === trashChapters.value.length,
)
const createOpen = ref(false)
const createTitle = ref('')
const creating = ref(false)
const createError = ref<string | null>(null)
const createInputRef = ref<HTMLInputElement | null>(null)
const importOpen = ref(false)
const importSaving = ref(false)
const importError = ref<string | null>(null)

const stageRef = ref<HTMLElement | null>(null)
let chapterController: AbortController | null = null
let chapterSeq = 0

const md = createMarkdown()

const activeIndex = computed(() => chapters.value.findIndex((c) => c.id === activeChapterId.value))
const prevChapter = computed(() => (activeIndex.value > 0 ? chapters.value[activeIndex.value - 1] : null))
const nextChapter = computed(() =>
  activeIndex.value >= 0 && activeIndex.value < chapters.value.length - 1
    ? chapters.value[activeIndex.value + 1]
    : null,
)
const dirty = computed(
  () =>
    mode.value === 'edit' &&
    chapterDetail.value !== null &&
    (editTitle.value !== chapterDetail.value.title || editContent.value !== chapterDetail.value.content),
)

/** 章头展示章级链接，以及小节锚点已找不到的失效链接；正常小节链接附着在正文标题旁。 */
const headLinks = computed(() => chapterLinks.value.filter((link) => !link.anchor || link.section_missing))

/** 章首「另见」文案：正常只显示作品名，失效时保留原小节或作品状态，便于决定是否移除。 */
function headLinkText(link: BookChapterLink): string {
  if (link.section_missing) {
    return `《${link.work_title || '已失效作品'}》（原小节「${link.title}」已不存在）`
  }
  if (link.work_deleted) return `《${link.title}》（作品已移除）`
  return `《${link.work_title || link.title}》`
}

/** 小节标题旁的内联链接文案：正常箭头加书名号，作品失效时降级为状态说明。 */
function inlineLinkText(link: BookChapterLink): string {
  if (link.valid) return `→《${link.work_title || link.title}》`
  return link.work_title ? `→《${link.work_title}》（作品已失效）` : '→ 作品已失效'
}

/** 复用 Markdown 渲染独立文本或章节；作品保留诗行，小节标题以稳定锚点为 id 并附着链接标记。 */
const renderedChapter = computed<{ html: string; headings: PageHeading[] }>(() => {
  const source = props.standalone ?? chapterDetail.value?.content ?? ''
  if (!source.trim()) return { html: '', headings: [] }

  const headings: PageHeading[] = []
  const anchors = chapterDetail.value?.headings ?? []
  const byAnchor = new Map<string, BookChapterLink[]>()
  for (const link of chapterLinks.value) {
    if (!link.anchor || link.section_missing) continue
    const list = byAnchor.get(link.anchor) ?? []
    list.push(link)
    byAnchor.set(link.anchor, list)
  }
  // 诗行不按普通 Markdown 软换行合并。
  md.set({ breaks: props.standalone !== undefined || Boolean(chapterDetail.value?.text_id) })
  const rawHtml = md.render(source.replace(ANCHOR_LINE_RE, ''))
  const doc = new DOMParser().parseFromString(rawHtml, 'text/html')
  const nodes = doc.body.querySelectorAll('h1, h2, h3, h4, h5, h6')
  nodes.forEach((node, idx) => {
    const anchor = anchors[idx]?.anchor
    const id = anchor ? `h-${anchor}` : `ch-h-${idx + 1}`
    node.id = id
    const level = Number(node.tagName.slice(1)) || 2
    const text = (node.textContent || '').trim() || `小节 ${idx + 1}`
    if (level <= 4) headings.push({ id, level, text, anchor })
    const attached = anchor ? byAnchor.get(anchor) : undefined
    if (!attached?.length) return
    const wrap = doc.createElement('span')
    wrap.className = 'qm-reader-hlinks'
    for (const link of attached) {
      const main = doc.createElement('button')
      main.type = 'button'
      main.className = `qm-reader-hlink-main${link.valid ? '' : ' is-invalid'}`
      main.dataset.linkWork = String(link.work_id)
      main.dataset.valid = link.valid ? '1' : '0'
      if (!link.valid) main.setAttribute('aria-disabled', 'true')
      main.textContent = inlineLinkText(link)
      wrap.appendChild(main)
      const remove = doc.createElement('button')
      remove.type = 'button'
      remove.className = 'qm-reader-hlink-x'
      remove.dataset.unlink = String(link.id)
      remove.setAttribute('aria-label', `移除链接 ${link.title}`)
      remove.textContent = '×'
      wrap.appendChild(remove)
    }
    node.appendChild(wrap)
  })
  return { html: doc.body.innerHTML, headings }
})

/** 拉取本书章节回收站；回收站仅辅助入口，失败时保留上次结果且不提示。 */
async function refreshTrash(): Promise<void> {
  trashLoading.value = true
  try {
    trashChapters.value = await fetchDeletedBookChapters(props.bookId)
    trashSelectedIds.value = trashSelectedIds.value.filter((id) =>
      trashChapters.value.some((c) => c.id === id),
    )
  } catch {
    // 章节回收站拉取失败不阻断阅读，保留现有列表
  } finally {
    trashLoading.value = false
  }
}

async function loadBookAndSelect(preferChapterId?: number | null): Promise<void> {
  selecting.value = false
  selectedChapterIds.value = []
  tocView.value = 'chapters'
  trashSelectedIds.value = []
  trashChapters.value = []
  void refreshTrash()
  loadingBook.value = true
  try {
    const detail = await fetchBookDetail(props.bookId)
    book.value = detail
    chapters.value = detail.chapters
    if (!detail.chapters.length) {
      activeChapterId.value = null
      chapterDetail.value = null
      return
    }
    const targetId =
      preferChapterId && detail.chapters.some((c) => c.id === preferChapterId)
        ? preferChapterId
        : detail.chapters[0].id
    await selectChapter(targetId)
  } catch (error) {
    pushToast({ message: messageOf(error, '加载书籍目录失败') })
  } finally {
    loadingBook.value = false
  }
}

async function selectChapter(id: number): Promise<void> {
  if (dirty.value) {
    const ok = await requestConfirm({
      title: '放弃未保存改动',
      description: '当前章节存在未保存的编辑内容，切换章节将丢失改动。',
      confirmLabel: '放弃并切换',
      danger: true,
    })
    if (!ok) return
  }

  activeChapterId.value = id
  if (isNarrow.value) tocOpen.value = false
  chapterDetail.value = null
  chapterLinks.value = []
  mode.value = 'read'
  chapterController?.abort()
  const seq = ++chapterSeq
  chapterController = new AbortController()
  loadingChapter.value = true
  try {
    const [detail, links] = await Promise.all([
      fetchBookChapterDetail(id, chapterController.signal),
      fetchChapterLinks(id, chapterController.signal).catch(() => [] as BookChapterLink[]),
    ])
    if (seq !== chapterSeq) return
    chapterDetail.value = detail
    chapterLinks.value = links
    editTitle.value = detail.title
    editContent.value = detail.content
    currentPage.value = 1
    collapsedOutlineIds.value = new Set()
    await nextTick()
    if (pagedViewportRef.value) pagedViewportRef.value.scrollLeft = 0
    recalcPagination(true)
    activeOutlineId.value = renderedChapter.value.headings[0]?.id ?? ''
  } catch (error) {
    if (seq !== chapterSeq) return
    if (isAppError(error) && error.kind === 'cancelled') return
    pushToast({ message: messageOf(error, '加载章节正文失败') })
  } finally {
    if (seq === chapterSeq) loadingChapter.value = false
  }
}

function enterEdit(): void {
  if (!chapterDetail.value) return
  editTitle.value = chapterDetail.value.title
  editContent.value = chapterDetail.value.content
  mode.value = 'edit'
}

/** 阅读 / 编辑是同一章节面板的即时视图切换；进入编辑时先拷贝当前正文草稿。 */
function changeReaderMode(nextMode: 'read' | 'edit'): void {
  if (nextMode === 'edit') enterEdit()
  else mode.value = 'read'
}

async function saveChapter(): Promise<void> {
  if (!chapterDetail.value || saving.value) return
  const title = editTitle.value.trim()
  if (!title) {
    pushToast({ message: '章节标题不能为空' })
    return
  }
  saving.value = true
  try {
    const updated = await updateBookChapter({
      id: chapterDetail.value.id,
      title,
      content: editContent.value,
    })
    chapterDetail.value = updated
    const item = chapters.value.find((c) => c.id === updated.id)
    if (item) {
      item.title = updated.title
      item.word_count = updated.word_count
    }
    // 正文保存后后端已按锚点刷新标题快照，这里取回最新链接状态。
    chapterLinks.value = await fetchChapterLinks(updated.id).catch(() => chapterLinks.value)
    mode.value = 'read'
    pushToast({ message: '章节已保存' })
  } catch (error) {
    pushToast({ message: messageOf(error, '保存章节失败') })
  } finally {
    saving.value = false
  }
}

/** 新建章节先弹窗收集标题，确认后创建空章并进入编辑态；未保存改动仍走既有确认。 */
async function openCreateChapter(): Promise<void> {
  if (creating.value) return
  if (dirty.value) {
    const ok = await requestConfirm({
      title: '放弃未保存改动',
      description: '当前章节存在未保存的编辑内容，新建章节将放弃改动。',
      confirmLabel: '放弃并新建',
      danger: true,
    })
    if (!ok) return
  }
  createTitle.value = ''
  createError.value = null
  createOpen.value = true
  await nextTick()
  createInputRef.value?.focus()
}

function closeCreateChapter(): void {
  if (!creating.value) createOpen.value = false
}

async function submitCreateChapter(): Promise<void> {
  if (creating.value) return
  const title = createTitle.value.trim()
  if (!title) {
    createError.value = '请输入章节标题'
    createInputRef.value?.focus()
    return
  }
  creating.value = true
  createError.value = null
  try {
    const created = await createBookChapter({
      book_id: props.bookId,
      title,
      content: '',
    })
    chapters.value.push({
      id: created.id,
      book_id: created.book_id,
      title: created.title,
      word_count: created.word_count,
      sort_order: created.sort_order,
      updated_at: created.updated_at,
    })
    activeChapterId.value = created.id
    chapterDetail.value = created
    chapterLinks.value = []
    editTitle.value = created.title
    editContent.value = created.content
    mode.value = 'edit'
    if (isNarrow.value) tocOpen.value = false
    createOpen.value = false
  } catch (error) {
    createError.value = messageOf(error, '新建章节失败')
  } finally {
    creating.value = false
  }
}

/** 退出多选并清空目录勾选。 */
function exitSelecting(): void {
  selecting.value = false
  selectedChapterIds.value = []
}

/** 进入或退出目录多选态；进入时清空旧的勾选。 */
function toggleSelecting(): void {
  if (selecting.value) {
    exitSelecting()
    return
  }
  selecting.value = true
  selectedChapterIds.value = []
}

function toggleChapterSelect(id: number): void {
  selectedChapterIds.value = selectedChapterIds.value.includes(id)
    ? selectedChapterIds.value.filter((x) => x !== id)
    : [...selectedChapterIds.value, id]
}

function toggleSelectAllChapters(): void {
  selectedChapterIds.value = allSelected.value ? [] : chapters.value.map((c) => c.id)
}

/** 目录面板切到章节回收站或返回目录；切换时清空两边的勾选。 */
function toggleTrashView(): void {
  exitSelecting()
  tocView.value = tocView.value === 'trash' ? 'chapters' : 'trash'
  trashSelectedIds.value = []
  selecting.value = false
  if (tocView.value === 'trash') void refreshTrash()
}

function toggleTrashSelect(id: number): void {
  trashSelectedIds.value = trashSelectedIds.value.includes(id)
    ? trashSelectedIds.value.filter((x) => x !== id)
    : [...trashSelectedIds.value, id]
}

function toggleSelectAllTrash(): void {
  trashSelectedIds.value = allTrashSelected.value ? [] : trashChapters.value.map((c) => c.id)
}

/**
 * 删除所选章节：普通章移入章节回收站（可恢复），收录项解除收录。
 * 当前章被删且有未保存改动时先确认放弃；删除后顺延选中下一章（无则上一章），全部删空回到空态。
 */
async function removeChapters(ids: number[]): Promise<void> {
  const uniqueIds = [...new Set(ids)]
  const targets = chapters.value.filter((c) => uniqueIds.includes(c.id))
  if (!targets.length) return
  const removesActive =
    activeChapterId.value !== null && uniqueIds.includes(activeChapterId.value)
  if (removesActive && dirty.value) {
    const ok = await requestConfirm({
      title: '放弃未保存改动',
      description: '当前章节存在未保存的编辑内容，删除所选章节将丢失改动。',
      confirmLabel: '放弃并删除',
      danger: true,
    })
    if (!ok) return
  }
  const normal = targets.filter((c) => !c.text_id)
  const refs = targets.filter((c) => c.text_id)
  const single = targets.length === 1 ? targets[0] : null
  const ok = await requestConfirm(
    single
      ? {
          title: single.text_id ? '解除收录' : '删除章节',
          description: single.text_id
            ? '从目录移除该引用，原作品和文本不变。'
            : `确认删除章节「${single.title}」？正文将移入章节回收站，可恢复。`,
          confirmLabel: single.text_id ? '解除收录' : '删除',
          danger: true,
        }
      : {
          title: `删除所选 ${targets.length} 章`,
          description:
            [
              normal.length ? `${normal.length} 个普通章移入章节回收站，可恢复` : '',
              refs.length ? `${refs.length} 个收录项直接解除收录，原作品与文本不变` : '',
            ]
              .filter(Boolean)
              .join('；') + '。',
          confirmLabel: '删除',
          danger: true,
        },
  )
  if (!ok) return
  try {
    if (single) await deleteBookChapter(single.id)
    else await deleteBookChapters(props.bookId, targets.map((c) => c.id))
    const removed = new Set(uniqueIds)
    const before = chapters.value
    const activeIdx =
      activeChapterId.value !== null
        ? before.findIndex((c) => c.id === activeChapterId.value)
        : -1
    chapters.value = before.filter((c) => !removed.has(c.id))
    exitSelecting()
    void refreshTrash()
    const parts: string[] = []
    if (normal.length) parts.push(`已删除 ${normal.length} 章`)
    if (refs.length) parts.push(`已解除收录 ${refs.length} 项`)
    pushToast({ message: parts.join('，') || '已删除' })
    if (removesActive) {
      // 未保存改动已在上面确认放弃，切章前退出编辑态避免再次弹出确认
      mode.value = 'read'
      if (chapters.value.length) {
        const next = chapters.value[Math.min(Math.max(activeIdx, 0), chapters.value.length - 1)]
        await selectChapter(next.id)
      } else {
        activeChapterId.value = null
        chapterDetail.value = null
        chapterLinks.value = []
      }
    }
  } catch (error) {
    pushToast({ message: messageOf(error, '删除章节失败') })
  }
}

/** 编辑态底部「删除本章 / 解除收录」：删除当前打开的章节。 */
async function removeCurrentChapter(): Promise<void> {
  if (!chapterDetail.value) return
  await removeChapters([chapterDetail.value.id])
}

/** 恢复后重读目录：保留仍在目录中的当前章；原无当前章时选中恢复后的第一章。 */
async function reloadDirectoryAfterRestore(): Promise<void> {
  try {
    const detail = await fetchBookDetail(props.bookId)
    book.value = detail
    const keepId = activeChapterId.value
    chapters.value = detail.chapters
    if (!detail.chapters.length) {
      activeChapterId.value = null
      chapterDetail.value = null
      chapterLinks.value = []
      mode.value = 'read'
      return
    }
    if (keepId === null || !detail.chapters.some((c) => c.id === keepId)) {
      await selectChapter(detail.chapters[0].id)
    }
  } catch (error) {
    pushToast({ message: messageOf(error, '刷新书籍目录失败') })
  }
}

/** 恢复回收站所选章节，回到原 sort_order 位置并刷新目录与回收站。 */
async function restoreSelectedChapters(): Promise<void> {
  if (trashBusy.value || !trashSelectedIds.value.length) return
  const ids = [...trashSelectedIds.value]
  trashBusy.value = true
  try {
    await restoreBookChapters(props.bookId, ids)
    pushToast({ message: `已恢复 ${ids.length} 章` })
    await refreshTrash()
    await reloadDirectoryAfterRestore()
  } catch (error) {
    pushToast({ message: messageOf(error, '恢复章节失败') })
  } finally {
    trashBusy.value = false
  }
}

/** 彻底删除回收站所选章节，确认后正文与软链接均不可恢复。 */
async function purgeSelectedChapters(): Promise<void> {
  if (trashBusy.value || !trashSelectedIds.value.length) return
  const ids = [...trashSelectedIds.value]
  const ok = await requestConfirm({
    title: '彻底删除章节',
    description: `彻底删除所选 ${ids.length} 章后，正文与章节软链接将无法恢复。`,
    confirmLabel: '彻底删除',
    danger: true,
  })
  if (!ok) return
  trashBusy.value = true
  try {
    await purgeBookChapters(props.bookId, ids)
    pushToast({ message: `已彻底删除 ${ids.length} 章` })
    await refreshTrash()
  } catch (error) {
    pushToast({ message: messageOf(error, '彻底删除失败') })
  } finally {
    trashBusy.value = false
  }
}

async function handleImportChapters(
  importedList: { title: string; content: string }[],
  replaceExisting: boolean,
): Promise<void> {
  importSaving.value = true
  importError.value = null
  try {
    const res = await importBookChapters({
      book_id: props.bookId,
      chapters: importedList,
      replace_existing: replaceExisting,
    })
    importOpen.value = false
    pushToast({ message: `已成功导入 ${res.length} 章` })
    await loadBookAndSelect(res[0]?.id ?? null)
  } catch (error) {
    importError.value = messageOf(error, '导入章节失败')
  } finally {
    importSaving.value = false
  }
}

/** 大纲树形结构、折叠、筛选与滚动跟随高亮。 */
interface OutlineNode {
  heading: PageHeading
  children: OutlineNode[]
}

interface FlatOutlineRow {
  heading: PageHeading
  relLevel: number
  hasChildren: boolean
  childCount: number
  isCollapsed: boolean
}

const outlineQuery = ref('')
const collapsedOutlineIds = ref<Set<string>>(new Set())
const pagedViewportRef = ref<HTMLElement | null>(null)
const pagedFlowRef = ref<HTMLElement | null>(null)
const pageGap = computed(() => (isNarrow.value ? 24 : 48))
const currentPage = ref(1)
const totalPages = ref(1)
const pageWidth = ref(0)
const activeOutlineId = ref('')
const scrollPct = computed(() => {
  if (totalPages.value <= 1) return chapterDetail.value ? 100 : 0
  return Math.min(100, Math.max(0, Math.round(((currentPage.value - 1) / (totalPages.value - 1)) * 100)))
})
const showToolbarCrumb = computed(() => currentPage.value > 1)
let pageResizeObserver: ResizeObserver | null = null
let wheelCooldownUntil = 0
let touchStartX = 0
let touchStartY = 0

const outlineTreeData = computed<{ roots: OutlineNode[]; minLevel: number }>(() => {
  const headings = renderedChapter.value.headings
  if (!headings.length) return { roots: [], minLevel: 2 }
  const minLevel = Math.min(...headings.map((h) => h.level))
  const roots: OutlineNode[] = []
  const stack: OutlineNode[] = []
  for (const heading of headings) {
    const node: OutlineNode = { heading, children: [] }
    while (stack.length && stack[stack.length - 1].heading.level >= heading.level) {
      stack.pop()
    }
    if (stack.length) {
      stack[stack.length - 1].children.push(node)
    } else {
      roots.push(node)
    }
    stack.push(node)
  }
  return { roots, minLevel }
})

const flatOutlineRows = computed<FlatOutlineRow[]>(() => {
  const { roots, minLevel } = outlineTreeData.value
  const q = outlineQuery.value.trim().toLowerCase()
  const rows: FlatOutlineRow[] = []

  function hasMatch(node: OutlineNode): boolean {
    if (!q) return true
    if (node.heading.text.toLowerCase().includes(q)) return true
    return node.children.some(hasMatch)
  }

  function walk(nodes: OutlineNode[]): void {
    for (const node of nodes) {
      if (!hasMatch(node)) continue
      const hasChildren = node.children.length > 0
      const isCollapsed = !q && collapsedOutlineIds.value.has(node.heading.id)
      const relLevel = Math.min(3, Math.max(0, node.heading.level - minLevel))
      rows.push({
        heading: node.heading,
        relLevel,
        hasChildren,
        childCount: node.children.length,
        isCollapsed,
      })
      if (hasChildren && !isCollapsed) {
        walk(node.children)
      }
    }
  }

  walk(roots)
  return rows
})

const allOutlineCollapsed = computed(() => {
  const parentIds: string[] = []
  function collect(nodes: OutlineNode[]): void {
    for (const n of nodes) {
      if (n.children.length) {
        parentIds.push(n.heading.id)
        collect(n.children)
      }
    }
  }
  collect(outlineTreeData.value.roots)
  return parentIds.length > 0 && parentIds.every((id) => collapsedOutlineIds.value.has(id))
})

const hasCollapsibleOutline = computed(() => {
  function check(nodes: OutlineNode[]): boolean {
    return nodes.some((n) => n.children.length > 0 || check(n.children))
  }
  return check(outlineTreeData.value.roots)
})

function toggleOutlineNode(id: string): void {
  const next = new Set(collapsedOutlineIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  collapsedOutlineIds.value = next
}

function toggleAllOutline(): void {
  if (allOutlineCollapsed.value) {
    collapsedOutlineIds.value = new Set()
    return
  }
  const next = new Set<string>()
  function collect(nodes: OutlineNode[]): void {
    for (const n of nodes) {
      if (n.children.length) {
        next.add(n.heading.id)
        collect(n.children)
      }
    }
  }
  collect(outlineTreeData.value.roots)
  collapsedOutlineIds.value = next
}

function recalcPagination(resetPage = false): void {
  const viewport = pagedViewportRef.value
  const flow = pagedFlowRef.value
  if (!viewport || !flow || mode.value !== 'read') return
  const width = viewport.clientWidth
  if (width <= 0) return
  pageWidth.value = width
  const gap = pageGap.value
  const stride = width + gap
  const pages = Math.max(1, Math.round((flow.scrollWidth + gap) / stride))
  totalPages.value = pages
  const target = resetPage ? 1 : Math.min(Math.max(1, currentPage.value), pages)
  currentPage.value = target
  viewport.scrollLeft = (target - 1) * stride
  syncOutlineByPage()
}

function syncOutlineByPage(): void {
  const flow = pagedFlowRef.value
  if (!flow || !renderedChapter.value.headings.length || pageWidth.value <= 0) return
  const stride = pageWidth.value + pageGap.value
  const flowLeft = flow.getBoundingClientRect().left
  const headingEls = flow.querySelectorAll<HTMLElement>(
    '.qm-preview h1[id], .qm-preview h2[id], .qm-preview h3[id], .qm-preview h4[id]',
  )
  let currentId = renderedChapter.value.headings[0]?.id ?? ''
  for (const h of headingEls) {
    const relLeft = h.getBoundingClientRect().left - flowLeft
    const p = Math.floor(Math.max(0, relLeft + 4) / stride) + 1
    if (p <= currentPage.value) {
      currentId = h.id
    } else {
      break
    }
  }
  if (currentId) activeOutlineId.value = currentId
}

function goToPage(page: number, smooth = true): void {
  const viewport = pagedViewportRef.value
  if (!viewport || pageWidth.value <= 0) return
  const clamped = Math.min(Math.max(1, page), totalPages.value)
  currentPage.value = clamped
  const stride = pageWidth.value + pageGap.value
  viewport.scrollTo({
    left: (clamped - 1) * stride,
    behavior: smooth ? 'smooth' : 'auto',
  })
  syncOutlineByPage()
}

function prevPage(): void {
  if (currentPage.value > 1) {
    goToPage(currentPage.value - 1)
  } else if (prevChapter.value) {
    void selectChapter(prevChapter.value.id)
  }
}

function nextPage(): void {
  if (currentPage.value < totalPages.value) {
    goToPage(currentPage.value + 1)
  } else if (nextChapter.value) {
    void selectChapter(nextChapter.value.id)
  }
}

function handlePageWheel(event: WheelEvent): void {
  if (mode.value !== 'read' || totalPages.value <= 1) return
  const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY
  if (Math.abs(delta) < 8) return
  event.preventDefault()
  const now = performance.now()
  if (now < wheelCooldownUntil) return
  wheelCooldownUntil = now + 260
  if (delta > 0) {
    if (currentPage.value < totalPages.value) goToPage(currentPage.value + 1)
  } else if (currentPage.value > 1) {
    goToPage(currentPage.value - 1)
  }
}

function handleTouchStart(event: TouchEvent): void {
  const touch = event.touches[0]
  if (!touch) return
  touchStartX = touch.clientX
  touchStartY = touch.clientY
}

function handleTouchEnd(event: TouchEvent): void {
  const touch = event.changedTouches[0]
  if (!touch) return
  const dx = touch.clientX - touchStartX
  const dy = touch.clientY - touchStartY
  if (Math.abs(dx) < 48 || Math.abs(dx) < Math.abs(dy) * 1.2) return
  if (dx < 0) nextPage()
  else prevPage()
}

function scrollToHeading(id: string): void {
  const flow = pagedFlowRef.value
  const el = flow?.querySelector<HTMLElement>(`#${CSS.escape(id)}`)
  if (el && flow && pageWidth.value > 0) {
    const stride = pageWidth.value + pageGap.value
    const relLeft = el.getBoundingClientRect().left - flow.getBoundingClientRect().left
    const targetPage = Math.floor(Math.max(0, relLeft + 4) / stride) + 1
    goToPage(targetPage)
  }
  activeOutlineId.value = id
  if (isRightDrawer.value) outlineOpen.value = false
}

/** 软链接创建成功后只刷新链接，不重载章节正文。 */
async function linkAdded(): Promise<void> {
  linking.value = false
  if (!chapterDetail.value) return
  try {
    chapterLinks.value = await fetchChapterLinks(chapterDetail.value.id)
    pushToast({ message: '已链接作品' })
  } catch (error) {
    pushToast({ message: messageOf(error, '刷新链接失败') })
  }
}

function openLink(link: BookChapterLink): void {
  if (!link.valid || link.work_deleted) {
    pushToast({ message: '该链接已失效，无法跳转' })
    return
  }
  emit('work', link.work_id)
}

async function removeLink(linkId: number): Promise<void> {
  try {
    await deleteChapterLink(linkId)
    chapterLinks.value = chapterLinks.value.filter((link) => link.id !== linkId)
    pushToast({ message: '已移除链接' })
  } catch (error) {
    pushToast({ message: messageOf(error, '移除链接失败') })
  }
}

/** 目录项右键菜单：提供「链接作品」与单条「删除章节 / 解除收录」，不在工具栏单列按钮。 */
function openChapterMenu(event: MouseEvent, chapter: BookChapterSummary): void {
  if (linking.value || selecting.value || tocView.value === 'trash') return
  linkMenu.value = { open: true, x: event.clientX, y: event.clientY, chapterId: chapter.id, anchor: '' }
}

/** 行尾「⋯」打开同一章节菜单：以按钮位置锚定，触屏与键盘触发不依赖右键坐标。 */
function openChapterMenuFromButton(event: MouseEvent, chapter: BookChapterSummary): void {
  if (linking.value || selecting.value || tocView.value === 'trash') return
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  linkMenu.value = { open: true, x: rect.left, y: rect.bottom + 2, chapterId: chapter.id, anchor: '' }
}

/** 页内大纲项只在具备稳定锚点时提供入口，带入锚点即固定该小节挂接位置。 */
function openHeadingLinkMenu(event: MouseEvent, heading: PageHeading): void {
  if (linking.value || !heading.anchor) return
  linkMenu.value = {
    open: true,
    x: event.clientX,
    y: event.clientY,
    chapterId: activeChapterId.value ?? 0,
    anchor: heading.anchor,
  }
}

/** 右键菜单选定后：删除直接走章节删除流程并确认；链接先切到目标章节（未保存改动仍走既有确认）再打开挂接面板。 */
async function onLinkMenuSelect(key: string): Promise<void> {
  if (key === 'delete') {
    const { chapterId } = linkMenu.value
    linkMenu.value.open = false
    if (chapterId) await removeChapters([chapterId])
    return
  }
  if (key !== 'link') return
  const { chapterId, anchor } = linkMenu.value
  linkMenu.value.open = false
  if (!chapterId) return
  if (chapterId !== activeChapterId.value) {
    await selectChapter(chapterId)
    if (chapterId !== activeChapterId.value || !chapterDetail.value) return
  }
  if (!chapterDetail.value) return
  linkAnchor.value = anchor
  linking.value = true
}

/** 正文内的小节链接标记由渲染 DOM 生成，点击走事件委托区分跳转与移除。 */
function handlePreviewClick(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  if (!target) return
  const remove = target.closest<HTMLElement>('[data-unlink]')
  if (remove) {
    event.preventDefault()
    void removeLink(Number(remove.dataset.unlink))
    return
  }
  const main = target.closest<HTMLElement>('[data-link-work]')
  if (!main) return
  event.preventDefault()
  if (main.dataset.valid !== '1') {
    pushToast({ message: '该链接已失效，无法跳转' })
    return
  }
  emit('work', Number(main.dataset.linkWork))
}

function handleGlobalKeydown(event: KeyboardEvent): void {
  if (props.standalone !== undefined) return
  if ((event.metaKey || event.ctrlKey) && event.key === '\\') {
    event.preventDefault()
    toggleFocusMode()
    return
  }
  if (
    mode.value !== 'read' ||
    !chapterDetail.value ||
    createOpen.value ||
    importOpen.value ||
    linking.value ||
    event.metaKey ||
    event.ctrlKey ||
    event.altKey
  ) {
    return
  }
  const target = event.target as HTMLElement | null
  if (
    target &&
    (target.tagName === 'INPUT' ||
      target.tagName === 'TEXTAREA' ||
      target.tagName === 'SELECT' ||
      target.tagName === 'BUTTON' ||
      target.isContentEditable)
  ) {
    return
  }
  if (event.key === 'PageDown' || event.key === 'ArrowRight' || (event.key === ' ' && !event.shiftKey)) {
    event.preventDefault()
    if (currentPage.value < totalPages.value) goToPage(currentPage.value + 1)
  } else if (event.key === 'PageUp' || event.key === 'ArrowLeft' || (event.key === ' ' && event.shiftKey)) {
    event.preventDefault()
    if (currentPage.value > 1) goToPage(currentPage.value - 1)
  }
}

watch(pagedViewportRef, (el) => {
  pageResizeObserver?.disconnect()
  if (!el) return
  pageResizeObserver = new ResizeObserver(() => {
    recalcPagination(false)
  })
  pageResizeObserver.observe(el)
  void nextTick(() => recalcPagination(false))
})

watch([renderedChapter, mode], () => {
  if (mode.value === 'read') {
    void nextTick(() => recalcPagination(false))
  }
})

onMounted(() => {
  if (props.bookId) void loadBookAndSelect()
  document.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  chapterController?.abort()
  pageResizeObserver?.disconnect()
  document.removeEventListener('keydown', handleGlobalKeydown)
})

watch(
  () => props.bookId,
  () => {
    void loadBookAndSelect()
  },
)
</script>

<template>
  <div v-if="standalone !== undefined" class="qm-sheet qm-reader-sheet">
    <div v-if="renderedChapter.html" class="qm-preview" v-html="renderedChapter.html"></div>
    <p v-else class="qm-reader-empty-inline">暂无正文</p>
  </div>
  <div v-else class="qm-reader-shell">
    <div
      v-if="(isNarrow && tocOpen) || (isRightDrawer && outlineOpen && chapterDetail && mode === 'read' && renderedChapter.headings.length)"
      class="qm-reader-toc-scrim"
      aria-hidden="true"
      @click="isNarrow && (tocOpen = false); isRightDrawer && (outlineOpen = false)"
    ></div>
    <!-- 左栏：全书章节目录 -->
    <aside
      class="qm-reader-toc"
      :class="{ 'is-collapsed': !tocOpen }"
      aria-label="书籍章节目录"
    >
      <div class="qm-reader-toc-head">
        <QmTooltip class="qm-reader-book-tip" :text="book?.title || '加载中…'">
          <strong class="qm-reader-book-name">{{ book?.title || '加载中…' }}</strong>
        </QmTooltip>
        <div class="qm-reader-toc-ops">
          <template v-if="tocView === 'chapters'">
            <QmTooltip text="导入章节">
              <QmButton icon-only size="sm" aria-label="导入章节" @click="importOpen = true">
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M8 2.6v7.2M5.3 7.2 8 9.9l2.7-2.7M3 12.6h10" />
                </svg>
              </QmButton>
            </QmTooltip>
            <QmTooltip text="新建章节">
              <QmButton icon-only size="sm" aria-label="新建章节" @click="openCreateChapter">
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M8 3.2v9.6M3.2 8h9.6" />
                </svg>
              </QmButton>
            </QmTooltip>
          </template>
          <span class="qm-reader-trash-wrap">
            <QmTooltip :text="tocView === 'trash' ? '返回章节目录' : '章节回收站'">
              <QmButton
                icon-only
                size="sm"
                :aria-label="tocView === 'trash' ? '返回章节目录' : '章节回收站'"
                :aria-pressed="tocView === 'trash'"
                @click="toggleTrashView"
              >
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M3.2 4.6h9.6M6.2 4.6V3.2h3.6v1.4M4.6 4.6l.5 8h5.8l.5-8M6.7 6.8v3.6M9.3 6.8v3.6" />
                </svg>
              </QmButton>
            </QmTooltip>
            <span v-if="tocView === 'chapters' && trashChapters.length" class="qm-reader-trash-badge">{{ trashChapters.length }}</span>
          </span>
        </div>
      </div>

      <template v-if="tocView === 'chapters'">
        <div v-if="!loadingBook && chapters.length" class="qm-reader-toc-controls">
          <div class="qm-reader-search-box">
            <svg class="qm-reader-search-icon" viewBox="0 0 16 16" aria-hidden="true">
              <circle cx="7" cy="7" r="4.6" />
              <path d="m10.5 10.5 3 3" />
            </svg>
            <input
              v-model="chapterQuery"
              type="text"
              class="qm-reader-search-input"
              placeholder="筛选章节…"
              aria-label="筛选章节"
            />
            <button
              v-if="chapterQuery"
              type="button"
              class="qm-reader-search-clear"
              aria-label="清除章节筛选"
              @click="chapterQuery = ''"
            >×</button>
          </div>
          <div class="qm-reader-toc-bar">
            <template v-if="selecting">
              <span class="qm-reader-toc-meta">已选 {{ selectedChapterIds.length }} / {{ chapters.length }}</span>
              <div class="qm-reader-toc-bar-ops">
                <QmButton variant="text" size="sm" @click="toggleSelectAllChapters">{{ allSelected ? '取消全选' : '全选' }}</QmButton>
                <QmButton variant="text" size="sm" @click="exitSelecting">退出</QmButton>
              </div>
            </template>
            <template v-else>
              <span class="qm-reader-toc-meta">
                {{ chapterQuery.trim() ? `匹配 ${filteredChapters.length} / ${chapters.length} 章` : `共 ${chapters.length} 章` }}
              </span>
              <QmButton variant="text" size="sm" @click="toggleSelecting">多选</QmButton>
            </template>
          </div>
        </div>

        <div v-if="loadingBook" class="qm-reader-toc-empty">加载目录…</div>
        <div v-else-if="!chapters.length" class="qm-reader-toc-empty">
          <p>暂无章节正文</p>
          <QmButton variant="primary" size="sm" @click="importOpen = true">导入文本拆章</QmButton>
          <QmButton variant="secondary" size="sm" @click="openCreateChapter">手动新建章节</QmButton>
        </div>
        <div v-else-if="!filteredChapters.length" class="qm-reader-toc-empty">
          <p>无匹配章节</p>
        </div>
        <ul v-else class="qm-reader-toc-list">
          <li
            v-for="{ chapter: ch, number } in filteredChapters"
            :key="ch.id"
            class="qm-reader-toc-item"
            :class="{ active: ch.id === activeChapterId, selected: selectedChapterIds.includes(ch.id), 'has-actions': !selecting }"
            @click="selecting ? toggleChapterSelect(ch.id) : selectChapter(ch.id)"
            @contextmenu.prevent="openChapterMenu($event, ch)"
          >
            <input
              v-if="selecting"
              type="checkbox"
              class="qm-reader-toc-check"
              :checked="selectedChapterIds.includes(ch.id)"
              :aria-label="`选择章节 ${ch.title}`"
              @click.stop
              @change="toggleChapterSelect(ch.id)"
            />
            <span class="qm-reader-toc-num">{{ number }}.</span>
            <QmTooltip class="qm-reader-toc-title-tip" :text="ch.title">
              <span class="qm-reader-toc-title">{{ ch.text_id ? '↗ ' : '' }}{{ ch.title }}</span>
            </QmTooltip>
            <span class="qm-reader-toc-wc">{{ formatWordCount(ch.word_count) }}</span>
            <button
              v-if="!selecting"
              type="button"
              class="qm-reader-toc-more"
              :aria-label="`章节操作 ${ch.title}`"
              @click.stop="openChapterMenuFromButton($event, ch)"
            >⋯</button>
          </li>
        </ul>
        <div v-if="selecting && chapters.length" class="qm-reader-toc-foot">
          <QmButton
            variant="danger"
            size="sm"
            :disabled="!selectedChapterIds.length"
            @click="removeChapters(selectedChapterIds)"
          >删除所选{{ selectedChapterIds.length ? ` (${selectedChapterIds.length})` : '' }}</QmButton>
        </div>
      </template>

      <template v-else>
        <div class="qm-reader-toc-bar">
          <span class="qm-reader-toc-meta">章节回收站{{ trashChapters.length ? `（${trashChapters.length}）` : '' }}</span>
          <div class="qm-reader-toc-bar-ops">
            <QmButton
              v-if="trashChapters.length"
              variant="text"
              size="sm"
              :disabled="trashBusy"
              @click="toggleSelectAllTrash"
            >{{ allTrashSelected ? '取消全选' : '全选' }}</QmButton>
            <QmButton variant="text" size="sm" @click="toggleTrashView">← 返回目录</QmButton>
          </div>
        </div>
        <div v-if="trashLoading && !trashChapters.length" class="qm-reader-toc-empty">加载回收站…</div>
        <div v-else-if="!trashChapters.length" class="qm-reader-toc-empty">
          <p>回收站为空</p>
        </div>
        <template v-else>
          <ul class="qm-reader-toc-list">
            <li
              v-for="ch in trashChapters"
              :key="ch.id"
              class="qm-reader-toc-item"
              :class="{ selected: trashSelectedIds.includes(ch.id) }"
              @click="toggleTrashSelect(ch.id)"
            >
              <input
                type="checkbox"
                class="qm-reader-toc-check"
                :checked="trashSelectedIds.includes(ch.id)"
                :aria-label="`选择已删除章节 ${ch.title}`"
                @click.stop
                @change="toggleTrashSelect(ch.id)"
              />
              <QmTooltip class="qm-reader-toc-title-tip" :text="ch.title">
                <span class="qm-reader-toc-title">{{ ch.title }}</span>
              </QmTooltip>
              <span class="qm-reader-toc-wc">{{ formatWordCount(ch.word_count) }}</span>
            </li>
          </ul>
          <div class="qm-reader-toc-foot">
            <QmButton
              variant="secondary"
              size="sm"
              :disabled="trashBusy || !trashSelectedIds.length"
              :loading="trashBusy"
              @click="restoreSelectedChapters"
            >恢复所选{{ trashSelectedIds.length ? ` (${trashSelectedIds.length})` : '' }}</QmButton>
            <QmButton
              variant="danger"
              size="sm"
              :disabled="trashBusy || !trashSelectedIds.length"
              @click="purgeSelectedChapters"
            >彻底删除{{ trashSelectedIds.length ? ` (${trashSelectedIds.length})` : '' }}</QmButton>
          </div>
        </template>
      </template>
    </aside>

    <!-- 中间：工具条 + 纸面阅读/编辑区 -->
    <section class="qm-reader-center">
      <header class="qm-toolbar qm-reader-toolbar">
        <div class="qm-reader-toolbar-group">
          <QmTooltip text="切换章节目录">
            <QmButton
              icon-only
              size="sm"
              :class="{ 'is-on': tocOpen }"
              aria-label="切换章节目录"
              @click="tocOpen = !tocOpen"
            >
              <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
                <path d="M6 2.8v10.4" />
              </svg>
            </QmButton>
          </QmTooltip>

          <QmButton v-if="chapterDetail?.text_id" variant="text" @click="removeCurrentChapter">解除收录</QmButton>
          <QmSegmented
            v-else-if="chapterDetail"
            :model-value="mode"
            :options="READER_MODE_OPTIONS"
            mode="tabs"
            label="阅读或编辑"
            id="qm-reader-mode-tabs"
            :density="isNarrow ? 'touch' : 'compact'"
            fit="content"
            @update:model-value="changeReaderMode"
          />
        </div>

        <div
          v-if="chapterDetail && mode === 'read'"
          class="qm-reader-crumb"
          :class="{ 'is-visible': showToolbarCrumb }"
          aria-hidden="true"
        >
          <span class="qm-reader-crumb-title">{{ chapterDetail.title }}</span>
          <span class="qm-reader-crumb-pct">第 {{ currentPage }} / {{ totalPages }} 页</span>
        </div>

        <div class="qm-reader-toolbar-group">
          <template v-if="chapterDetail && mode === 'edit'">
            <QmButton variant="danger" size="sm" @click="removeCurrentChapter">删除本章</QmButton>
            <QmButton variant="primary" size="sm" :loading="saving" @click="saveChapter">保存章节</QmButton>
          </template>
          <template v-else>
            <QmTooltip :text="focusMode ? '恢复侧栏 (⌘\\)' : '专注阅读 (⌘\\)'">
              <QmButton
                icon-only
                size="sm"
                :class="{ 'is-on': focusMode }"
                :aria-label="focusMode ? '恢复侧栏' : '专注阅读'"
                @click="toggleFocusMode"
              >
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M10 2.5h3.5V6M6 13.5H2.5V10M13.5 2.5 9.2 6.8M2.5 13.5l4.3-4.3" />
                </svg>
              </QmButton>
            </QmTooltip>
            <QmTooltip
              v-if="chapterDetail && renderedChapter.headings.length"
              :text="outlineOpen ? '收起大纲' : '展开大纲'"
            >
              <QmButton
                icon-only
                size="sm"
                class="qm-reader-outline-toggle"
                :class="{ 'is-on': outlineOpen }"
                :aria-label="outlineOpen ? '收起大纲' : '展开大纲'"
                @click="outlineOpen = !outlineOpen"
              >
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
                  <path d="M10 2.8v10.4" />
                </svg>
              </QmButton>
            </QmTooltip>
          </template>
        </div>

        <div v-if="chapterDetail && mode === 'read'" class="qm-reader-progress-track" aria-hidden="true">
          <div class="qm-reader-progress-fill" :style="{ width: `${scrollPct}%` }"></div>
        </div>
      </header>

      <div
        ref="stageRef"
        id="qm-reader-mode-panel"
        class="qm-stage"
        :class="{ 'is-paged': mode === 'read' && Boolean(chapterDetail) && !loadingChapter }"
        :role="chapterDetail && !chapterDetail.text_id ? 'tabpanel' : undefined"
        :aria-labelledby="chapterDetail && !chapterDetail.text_id ? mode === 'read' ? 'qm-reader-mode-read' : 'qm-reader-mode-edit' : undefined"
      >
        <div v-if="loadingChapter" class="qm-reader-empty">正在加载章节正文…</div>
        <div v-else-if="!chapterDetail" class="qm-reader-empty">
          <p>请从左侧选择章节，或导入整本 `.txt` / `.md` 文本。</p>
        </div>

        <!-- 阅读态：固定视口高度的横向多栏分页阅读 -->
        <article v-else-if="mode === 'read'" class="qm-sheet qm-reader-sheet is-paged">
          <div
            ref="pagedViewportRef"
            class="qm-reader-paged-viewport"
            @wheel="handlePageWheel"
            @touchstart.passive="handleTouchStart"
            @touchend.passive="handleTouchEnd"
          >
            <div
              ref="pagedFlowRef"
              class="qm-reader-paged-flow"
              :style="{
                '--page-w': pageWidth ? `${pageWidth}px` : '100%',
                '--page-gap': `${pageGap}px`,
              }"
            >
              <header class="qm-doc-head">
                <div class="qm-doc-kicker">
                  <span class="qm-doc-kicker-tag">第 {{ activeIndex + 1 }} / {{ chapters.length }} 章</span>
                  <span class="qm-reader-meta-stat">{{ chapterDetail.word_count.toLocaleString('zh-CN') }} 字</span>
                </div>
                <h1 class="qm-reader-ch-title">{{ chapterDetail.title }}</h1>
                <div v-if="headLinks.length" class="qm-reader-wlinks" aria-label="本章链接的作品">
                  <span class="qm-reader-wlinks-label">另见</span>
                  <span
                    v-for="link in headLinks"
                    :key="link.id"
                    class="qm-reader-wlink"
                    :class="{ 'is-invalid': !link.valid }"
                  >
                    <button
                      type="button"
                      class="qm-reader-wlink-main"
                      :aria-disabled="!link.valid || undefined"
                      @click="openLink(link)"
                    >{{ headLinkText(link) }}</button>
                    <button
                      type="button"
                      class="qm-reader-wlink-x"
                      :aria-label="`移除链接 ${link.title}`"
                      @click="removeLink(link.id)"
                    >×</button>
                  </span>
                </div>
              </header>

              <div
                v-if="renderedChapter.html"
                class="qm-preview"
                v-html="renderedChapter.html"
                @click="handlePreviewClick"
              ></div>
              <p v-else class="qm-reader-empty-inline">{{ chapterDetail.text_id ? '此版本暂无正文，请在作品中编辑。' : '本章暂无正文，点击上方「编辑」开始录入。' }}</p>
            </div>
          </div>

          <footer class="qm-reader-paged-bar">
            <button
              type="button"
              class="qm-reader-page-btn"
              :disabled="currentPage <= 1 && !prevChapter"
              @click="prevPage"
            >
              <span class="qm-reader-page-dir">{{ currentPage > 1 ? '‹ 上一页' : '← 上一章' }}</span>
              <span v-if="currentPage <= 1 && prevChapter" class="qm-reader-page-sub">{{ prevChapter.title }}</span>
            </button>

            <div class="qm-reader-page-indicator" aria-live="polite">
              <span class="qm-reader-page-cur">{{ currentPage }}</span>
              <span class="qm-reader-page-sep">/</span>
              <span class="qm-reader-page-total">{{ totalPages }} 页</span>
            </div>

            <button
              type="button"
              class="qm-reader-page-btn is-next"
              :disabled="currentPage >= totalPages && !nextChapter"
              @click="nextPage"
            >
              <span class="qm-reader-page-dir">{{ currentPage < totalPages ? '下一页 ›' : '下一章 →' }}</span>
              <span v-if="currentPage >= totalPages && nextChapter" class="qm-reader-page-sub">{{ nextChapter.title }}</span>
            </button>
          </footer>
        </article>

        <!-- 编辑态 -->
        <div v-else class="qm-sheet qm-reader-sheet qm-reader-editor">
          <input
            v-model="editTitle"
            class="qm-doc-title-input"
            maxlength="255"
            placeholder="章节标题"
            aria-label="章节标题"
          />
          <textarea
            v-model="editContent"
            class="qm-input qm-reader-textarea"
            placeholder="在此输入或粘贴本章 Markdown / 纯文本正文…"
            aria-label="章节正文"
          />
        </div>
      </div>
    </section>

    <!-- 右栏：当前章页内分标题大纲（Apple HIG Outline View） -->
    <aside
      v-if="chapterDetail && mode === 'read' && renderedChapter.headings.length"
      class="qm-reader-outline"
      :class="{ 'is-collapsed': !outlineOpen }"
      aria-label="页内分标题"
    >
      <div class="qm-reader-outline-head">
        <span>本章标题</span>
        <span class="qm-reader-outline-total">{{ renderedChapter.headings.length }} 节</span>
      </div>
      <div class="qm-reader-outline-filter">
        <div class="qm-reader-search-box">
          <svg class="qm-reader-search-icon" viewBox="0 0 16 16" aria-hidden="true">
            <circle cx="7" cy="7" r="4.6" />
            <path d="m10.5 10.5 3 3" />
          </svg>
          <input
            v-model="outlineQuery"
            type="text"
            class="qm-reader-search-input"
            placeholder="筛选标题…"
            aria-label="筛选大纲标题"
          />
          <button
            v-if="outlineQuery"
            type="button"
            class="qm-reader-search-clear"
            aria-label="清除大纲筛选"
            @click="outlineQuery = ''"
          >×</button>
        </div>
        <QmTooltip :text="allOutlineCollapsed ? '展开全部层级' : '收起全部层级'">
          <QmButton
            icon-only
            size="sm"
            :disabled="!hasCollapsibleOutline || Boolean(outlineQuery.trim())"
            :aria-label="allOutlineCollapsed ? '展开全部层级' : '收起全部层级'"
            @click="toggleAllOutline"
          >
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <path v-if="allOutlineCollapsed" d="m4.5 6.5 3.5-3 3.5 3M4.5 9.5l3.5 3 3.5-3" />
              <path v-else d="m4.5 4.5 3.5 3 3.5-3M4.5 11.5l3.5-3 3.5 3" />
            </svg>
          </QmButton>
        </QmTooltip>
      </div>
      <nav class="qm-reader-outline-tree" aria-label="章节大纲">
        <div v-if="!flatOutlineRows.length" class="qm-reader-outline-empty">无匹配标题</div>
        <div
          v-for="row in flatOutlineRows"
          :key="row.heading.id"
          class="qm-reader-outline-row"
          :class="{ 'is-active': activeOutlineId === row.heading.id }"
          :data-rel="row.relLevel"
          :style="{ '--indent': `${row.relLevel * 16}px` }"
          :aria-current="activeOutlineId === row.heading.id ? 'location' : undefined"
          @contextmenu.prevent="openHeadingLinkMenu($event, row.heading)"
        >
          <button
            v-if="row.hasChildren"
            type="button"
            class="qm-reader-outline-tri"
            :class="{ 'is-collapsed': row.isCollapsed }"
            :aria-expanded="!row.isCollapsed"
            aria-label="展开或收起子标题"
            @click.stop="toggleOutlineNode(row.heading.id)"
          >
            <svg viewBox="0 0 16 16" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="m4.5 6 3.5 3.5L11.5 6" />
            </svg>
          </button>
          <span v-else class="qm-reader-outline-spacer" aria-hidden="true"></span>
          <QmTooltip class="qm-reader-outline-tip" :text="row.heading.text">
            <button
              type="button"
              class="qm-reader-outline-label"
              @click="scrollToHeading(row.heading.id)"
            >{{ row.heading.text }}</button>
          </QmTooltip>
          <span v-if="row.hasChildren" class="qm-reader-outline-count">{{ row.childCount }}</span>
        </div>
      </nav>
    </aside>

    <BookChapterImportDialog
      :open="importOpen"
      :book-title="book?.title || ''"
      :has-existing-chapters="chapters.length > 0"
      :saving="importSaving"
      :error="importError"
      @submit="handleImportChapters"
      @close="importOpen = false"
    />
  </div>
  <WorkLinkPicker
    v-if="linking && chapterDetail"
    :chapter-id="chapterDetail.id"
    :chapter-title="chapterDetail.title"
    :headings="chapterDetail.headings"
    :initial-anchor="linkAnchor"
    @added="linkAdded"
    @close="linking = false"
  />
  <ContextMenu
    :open="linkMenu.open"
    :x="linkMenu.x"
    :y="linkMenu.y"
    :items="linkMenuItems"
    @select="onLinkMenuSelect"
    @close="linkMenu.open = false"
  />
  <Teleport to="body">
    <div v-if="createOpen" class="qm-scrim" @click.self="closeCreateChapter">
      <form
        class="qm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-create-chapter-title"
        @submit.prevent="submitCreateChapter"
        @keydown.esc="closeCreateChapter"
      >
        <div class="qm-dialog-head">
          <h2 id="qm-create-chapter-title">新建章节</h2>
        </div>
        <div class="qm-dialog-body">
          <label class="qm-field">
            <span class="qm-field-label">章节标题</span>
            <input
              ref="createInputRef"
              v-model="createTitle"
              class="qm-input"
              type="text"
              maxlength="255"
              placeholder="输入章节标题"
              aria-label="章节标题"
              :disabled="creating"
              @input="createError = null"
            />
          </label>
          <p class="qm-dialog-msg" role="alert">{{ createError || '' }}</p>
        </div>
        <div class="qm-dialog-actions">
          <QmButton variant="secondary" size="md" :disabled="creating" @click="closeCreateChapter">取消</QmButton>
          <QmButton variant="primary" size="md" type="submit" :loading="creating">新建</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-reader-shell {
  flex: 1;
  min-width: 0;
  width: 100%;
  height: 100%;
  min-height: 0;
  display: flex;
  background: var(--bg);
}

/* ==========================================================================
   左栏：书籍章节目录
   ========================================================================== */
.qm-reader-toc {
  width: 276px;
  flex-shrink: 0;
  background: var(--surface);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  transition:
    width var(--dur-layout) var(--ease),
    opacity 180ms var(--ease),
    border-color 180ms var(--ease);
}

.qm-reader-toc.is-collapsed {
  width: 0;
  opacity: 0;
  border-right-color: transparent;
  pointer-events: none;
  visibility: hidden;
  transition:
    width var(--dur-layout) var(--ease),
    opacity 150ms var(--ease),
    border-color 150ms var(--ease),
    visibility 0s linear var(--dur-layout);
}

.qm-reader-toc > * {
  min-width: 248px;
}

.qm-reader-toc-head {
  padding: 11px 10px 10px 12px;
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.qm-reader-book-tip {
  flex: 1;
  min-width: 0;
}

.qm-reader-book-name {
  flex: 1;
  font-size: 13.5px;
  font-weight: 650;
  letter-spacing: -0.01em;
  line-height: 1.3;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text);
}

.qm-reader-toc-ops {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.qm-reader-toc-ops :deep(.qm-btn.is-icon) {
  width: 26px;
  min-width: 26px;
  min-height: 26px;
}

.qm-reader-toc-controls {
  padding: 10px 12px 4px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-reader-search-box {
  position: relative;
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
}

.qm-reader-search-icon {
  position: absolute;
  left: 9px;
  width: 13px;
  height: 13px;
  color: var(--text-3);
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
  pointer-events: none;
}

.qm-reader-search-input {
  width: 100%;
  height: 28px;
  padding: 0 24px 0 28px;
  border-radius: 7px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  font-family: inherit;
  font-size: 12px;
  color: var(--text);
  transition:
    background var(--dur) var(--ease),
    border-color var(--dur) var(--ease),
    box-shadow var(--dur) var(--ease);
}

.qm-reader-search-input::placeholder {
  color: var(--text-3);
}

.qm-reader-search-input:focus {
  background: var(--surface);
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
  outline: none;
}

.qm-reader-search-clear {
  position: absolute;
  right: 5px;
  width: 18px;
  height: 18px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--text-3);
  font-size: 13px;
  line-height: 1;
  display: grid;
  place-items: center;
  cursor: pointer;
}

.qm-reader-search-clear:hover {
  background: var(--chip);
  color: var(--text);
}

.qm-reader-toc-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  list-style: none;
  margin: 0;
  padding: 4px 8px 16px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-reader-toc-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  padding: 5px 10px;
  border-radius: 7px;
  cursor: pointer;
  color: var(--text-2);
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
}

.qm-reader-toc-item:hover {
  background: var(--surface-2);
  color: var(--text);
}

/* Apple HIG 选中态（§12）：柔底 + 字重 + 主色，不染蓝字不加竖条 */
.qm-reader-toc-item.active {
  background: var(--accent-soft);
  color: var(--text);
}

.qm-reader-toc-item.active .qm-reader-toc-title {
  font-weight: 600;
  color: var(--text);
}

.qm-reader-toc-item.active .qm-reader-toc-num {
  color: var(--accent);
  font-weight: 600;
}

.qm-reader-toc-item.active .qm-reader-toc-wc {
  color: var(--text-2);
}

.qm-reader-toc-num {
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
  min-width: 18px;
  text-align: right;
  flex-shrink: 0;
}

.qm-reader-toc-title-tip {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.qm-reader-toc-title {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-toc-wc {
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
  flex-shrink: 0;
  transition: opacity var(--dur) var(--ease);
}

/* 行尾「⋯」：桌面悬停时让字数淡出、把行尾让给操作入口；菜单与右键相同 */
.qm-reader-toc-more {
  position: absolute;
  top: 50%;
  right: 4px;
  transform: translateY(-50%);
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-3);
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  transition: opacity var(--dur) var(--ease), color var(--dur) var(--ease);
}

.qm-reader-toc-item:hover .qm-reader-toc-more,
.qm-reader-toc-more:focus-visible {
  opacity: 1;
}

.qm-reader-toc-more:hover {
  color: var(--text);
}

.qm-reader-toc-item.has-actions:hover .qm-reader-toc-wc {
  opacity: 0;
}

@media (hover: none), (pointer: coarse) {
  .qm-reader-toc-more {
    opacity: 1;
    width: 30px;
    height: 30px;
    font-size: 15px;
  }
  .qm-reader-toc-item.has-actions {
    padding-right: 42px;
  }
  .qm-reader-toc-item.has-actions:hover .qm-reader-toc-wc {
    opacity: 1;
  }
}

.qm-reader-toc-empty {
  padding: 24px 12px;
  text-align: center;
  color: var(--text-3);
  font-size: 12.5px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
}

.qm-reader-toc-bar {
  padding: 2px 2px 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  min-height: 26px;
}

.qm-reader-toc-meta {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11.5px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}

.qm-reader-toc-bar-ops {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.qm-reader-toc-item.selected {
  background: var(--accent-soft);
}

.qm-reader-toc-check {
  width: 15px;
  height: 15px;
  margin: 0;
  flex-shrink: 0;
  accent-color: var(--accent);
  cursor: pointer;
}

.qm-reader-toc-foot {
  display: flex;
  gap: 8px;
  padding: 10px 12px;
  border-top: 1px solid var(--line);
  background: var(--surface);
  animation: qm-fade-in 150ms var(--ease);
}

.qm-reader-toc-foot .qm-btn {
  flex: 1;
  min-width: 0;
}

.qm-reader-trash-wrap {
  position: relative;
  display: inline-flex;
}

.qm-reader-trash-badge {
  position: absolute;
  top: -3px;
  right: -3px;
  min-width: 14px;
  height: 14px;
  padding: 0 3px;
  border-radius: 999px;
  background: var(--chip);
  color: var(--text-2);
  font-size: 10px;
  line-height: 14px;
  text-align: center;
  pointer-events: none;
}

/* ==========================================================================
   中栏：毛玻璃工具条 + 纸面正文
   ========================================================================== */
.qm-reader-center {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--bg);
}

.qm-reader-toolbar {
  position: relative;
  flex: none;
  height: 46px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 0 16px;
  background: var(--bar-bg);
  backdrop-filter: blur(16px) saturate(160%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
  border-bottom: 1px solid var(--line);
  z-index: 15;
}

@media (prefers-reduced-transparency: reduce) {
  .qm-reader-toolbar {
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    background: var(--surface);
  }
}

.qm-reader-toolbar-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.qm-reader-toolbar .qm-seg {
  background: var(--surface-2);
}

.qm-reader-crumb {
  position: absolute;
  left: 50%;
  transform: translateX(-50%);
  max-width: 36%;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-2);
  opacity: 0;
  pointer-events: none;
  transition: opacity 200ms ease;
}

.qm-reader-crumb.is-visible {
  opacity: 1;
}

.qm-reader-crumb-title {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-weight: 500;
  color: var(--text);
}

.qm-reader-crumb-pct {
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
  flex-shrink: 0;
}

.qm-reader-progress-track {
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  background: transparent;
  pointer-events: none;
  overflow: hidden;
}

.qm-reader-progress-fill {
  height: 100%;
  background: var(--accent);
  opacity: 0.75;
  transition: width 100ms linear;
}

/* 纸面层次（1px 发丝线 + 多层轻柔环境阴影）与 36 字自适应版心（§20） */
.qm-reader-sheet {
  width: 100%;
  max-width: calc(var(--reading-size) * 36 + 84px);
  border: 0;
  border-radius: 14px;
  box-shadow:
    0 0 0 1px rgba(0, 0, 0, 0.045),
    0 2px 6px rgba(0, 0, 0, 0.025),
    0 12px 32px rgba(0, 0, 0, 0.035);
  transition:
    max-width 200ms var(--ease),
    background 200ms ease,
    box-shadow 200ms ease;
}

:global(html[data-theme="dark"]) .qm-reader-sheet {
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.07),
    0 8px 28px rgba(0, 0, 0, 0.36);
}

.qm-doc-head {
  padding-bottom: 22px;
  margin-bottom: 26px;
  border-bottom: 1px solid var(--line);
}

.qm-doc-kicker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.qm-doc-kicker-tag {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 9px;
  border-radius: var(--radius-pill);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.01em;
}

.qm-reader-meta-stat {
  font-size: 12px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}

.qm-reader-ch-title {
  margin: 0;
  font-size: clamp(22px, 2.2vw, 28px);
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: -0.025em;
  color: var(--text);
}

/* 正文标题层级与块级题解/引用（§20） */
.qm-reader-sheet :deep(.qm-preview) {
  text-align: left;
  letter-spacing: 0;
}

.qm-reader-sheet :deep(.qm-preview h2) {
  font-size: 1.32em;
  font-weight: 700;
  line-height: 1.35;
  letter-spacing: -0.02em;
  margin: 2.1em 0 0.75em;
  padding-bottom: 0.42em;
  border-bottom: 1px solid var(--line);
  scroll-margin-top: 20px;
}

.qm-reader-sheet :deep(.qm-preview h2:first-child) {
  margin-top: 0;
}

.qm-reader-sheet :deep(.qm-preview h3) {
  font-size: 1.12em;
  font-weight: 650;
  line-height: 1.4;
  letter-spacing: -0.015em;
  margin: 1.65em 0 0.65em;
  scroll-margin-top: 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
}

.qm-reader-sheet :deep(.qm-preview h3::before) {
  content: "";
  display: inline-block;
  width: 3px;
  height: 0.92em;
  border-radius: 2px;
  background: var(--accent);
  opacity: 0.65;
  transform: translateY(1px);
  flex-shrink: 0;
}

.qm-reader-sheet :deep(.qm-preview blockquote) {
  margin: 1em 0 1.25em;
  padding: 14px 18px;
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border-left: 2.5px solid var(--line-strong);
  color: var(--text-2);
}

.qm-reader-sheet :deep(.qm-preview blockquote p) {
  margin: 0.45em 0;
  color: var(--text-2);
}

.qm-reader-sheet :deep(.qm-preview blockquote p:first-child) {
  margin-top: 0;
}

.qm-reader-sheet :deep(.qm-preview blockquote p:last-child) {
  margin-bottom: 0;
}

/* 固定视口高度的横向多栏分页阅读容器 */
.qm-stage.is-paged {
  overflow: hidden;
  padding: 20px 24px 24px;
}

.qm-reader-sheet.is-paged {
  flex: 1;
  min-height: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 28px 42px 18px;
}

.qm-reader-paged-viewport {
  flex: 1;
  min-height: 0;
  width: 100%;
  overflow: hidden;
  position: relative;
  touch-action: pan-y;
}

.qm-reader-paged-flow {
  height: 100%;
  width: 100%;
  column-width: var(--page-w, 100%);
  column-gap: var(--page-gap, 48px);
  column-fill: auto;
}

.qm-reader-paged-flow .qm-doc-head {
  break-inside: avoid;
  break-after: avoid-column;
}

.qm-reader-paged-flow :deep(.qm-preview h2),
.qm-reader-paged-flow :deep(.qm-preview h3),
.qm-reader-paged-flow :deep(.qm-preview h4) {
  break-after: avoid;
}

.qm-reader-paged-flow :deep(.qm-preview .qm-code-card),
.qm-reader-paged-flow :deep(.qm-preview img) {
  break-inside: avoid;
}

/* 底部翻页栏：上一页 / 页码 / 下一页 */
.qm-reader-paged-bar {
  flex: none;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--line);
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 12px;
}

.qm-reader-page-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
  justify-self: start;
  height: 32px;
  padding: 0 12px;
  border-radius: var(--radius);
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--text);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color var(--dur) var(--ease), background var(--dur) var(--ease);
}

.qm-reader-page-btn:hover:not(:disabled) {
  border-color: var(--line-strong);
  background: var(--surface-2);
}

.qm-reader-page-btn:disabled {
  opacity: 0.38;
  cursor: not-allowed;
}

.qm-reader-page-btn.is-next {
  justify-self: end;
}

.qm-reader-page-dir {
  flex: none;
  white-space: nowrap;
}

.qm-reader-page-sub {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11.5px;
  color: var(--text-3);
}

.qm-reader-page-indicator {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
  white-space: nowrap;
}

.qm-reader-page-cur {
  color: var(--text);
  font-weight: 600;
}

.qm-reader-page-sep {
  opacity: 0.6;
}

.qm-reader-editor {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 72vh;
}

.qm-reader-textarea {
  flex: 1;
  min-height: 55vh;
  resize: vertical;
  font-family: var(--mono);
  font-size: var(--reading-size);
  line-height: 1.7;
}

/* ==========================================================================
   右栏：本章标题大纲（Apple HIG Outline View §12）
   ========================================================================== */
.qm-reader-outline {
  width: 272px;
  flex-shrink: 0;
  background: var(--surface);
  border-left: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  transition:
    width var(--dur-layout) var(--ease),
    opacity 180ms var(--ease),
    border-color 180ms var(--ease);
}

.qm-reader-outline.is-collapsed {
  width: 0;
  opacity: 0;
  border-left-color: transparent;
  pointer-events: none;
  visibility: hidden;
  transition:
    width var(--dur-layout) var(--ease),
    opacity 150ms var(--ease),
    border-color 150ms var(--ease),
    visibility 0s linear var(--dur-layout);
}

.qm-reader-outline > * {
  min-width: 248px;
}

.qm-reader-outline-head {
  padding: 12px 12px 8px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--line);
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--text-2);
}

.qm-reader-outline-total {
  font-size: 11px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
}

.qm-reader-outline-filter {
  padding: 10px 12px 6px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.qm-reader-outline-tree {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 4px 8px 18px;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.qm-reader-outline-empty {
  padding: 20px 12px;
  text-align: center;
  font-size: 12px;
  color: var(--text-3);
}

.qm-reader-outline-row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 29px;
  padding: 3px 8px 3px calc(8px + var(--indent, 0px));
  border-radius: 6px;
  transition: background var(--dur) var(--ease);
}

.qm-reader-outline-row:hover {
  background: var(--surface-2);
}

.qm-reader-outline-row.is-active {
  background: var(--accent-soft);
}

.qm-reader-outline-row.is-active::before {
  content: "";
  position: absolute;
  left: 0;
  top: 5px;
  bottom: 5px;
  width: 2.5px;
  border-radius: 2px;
  background: var(--accent);
}

.qm-reader-outline-tri {
  width: 16px;
  height: 16px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text-3);
  flex-shrink: 0;
  padding: 0;
  cursor: pointer;
  transition: transform var(--dur) var(--ease), color var(--dur) var(--ease), background var(--dur) var(--ease);
}

.qm-reader-outline-tri:hover {
  background: var(--chip);
  color: var(--text);
}

.qm-reader-outline-tri.is-collapsed svg {
  transform: rotate(-90deg);
}

.qm-reader-outline-spacer {
  width: 16px;
  flex-shrink: 0;
}

.qm-reader-outline-tip {
  flex: 1;
  min-width: 0;
}

.qm-reader-outline-label {
  flex: 1;
  min-width: 0;
  border: 0;
  background: transparent;
  padding: 2px 0;
  text-align: left;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1.4;
  cursor: pointer;
  font-size: 13px;
  font-weight: 650;
  color: var(--text);
}

.qm-reader-outline-row[data-rel="0"] {
  margin-top: 4px;
}

.qm-reader-outline-row[data-rel="0"]:first-child {
  margin-top: 0;
}

.qm-reader-outline-row[data-rel="1"] .qm-reader-outline-label {
  font-size: 12.5px;
  font-weight: 450;
  color: var(--text-2);
}

.qm-reader-outline-row[data-rel="2"] .qm-reader-outline-label {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-2);
}

.qm-reader-outline-row[data-rel="3"] .qm-reader-outline-label {
  font-size: 11.5px;
  font-weight: 400;
  color: var(--text-3);
}

.qm-reader-outline-row:hover .qm-reader-outline-label,
.qm-reader-outline-row.is-active .qm-reader-outline-label {
  color: var(--text);
}

.qm-reader-outline-row.is-active .qm-reader-outline-label {
  font-weight: 600;
}

.qm-reader-outline-count {
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
  padding: 1px 5px;
  border-radius: 999px;
  background: var(--surface-2);
  flex-shrink: 0;
}

/* 章节作品软链接（文本链）：章首「另见」行与正文标题后的内联链接。 */
.qm-reader-wlinks {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 14px;
  font-size: 12.5px;
}

.qm-reader-wlinks-label {
  flex: none;
  font-size: 11px;
  letter-spacing: 0.06em;
  color: var(--text-3);
}

.qm-reader-wlink {
  display: inline-flex;
  align-items: baseline;
  max-width: 100%;
}

.qm-reader-wlink-main,
:deep(.qm-reader-hlink-main) {
  display: inline-block;
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--accent);
  font: inherit;
  font-size: 12.5px;
  font-weight: 500;
  text-align: left;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
}

.qm-reader-wlink:hover .qm-reader-wlink-main,
:deep(.qm-reader-hlink-main:hover) {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.qm-reader-wlink.is-invalid .qm-reader-wlink-main,
:deep(.qm-reader-hlink-main.is-invalid) {
  color: var(--text-3);
  cursor: default;
}

.qm-reader-wlink.is-invalid:hover .qm-reader-wlink-main,
:deep(.qm-reader-hlink-main.is-invalid:hover) {
  text-decoration: none;
}

.qm-reader-wlink-x,
:deep(.qm-reader-hlink-x) {
  flex: none;
  border: 0;
  padding: 1px 3px;
  border-radius: 4px;
  background: transparent;
  color: var(--text-3);
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  transition: opacity var(--dur) var(--ease), background var(--dur) var(--ease), color var(--dur) var(--ease);
}

.qm-reader-wlink:hover .qm-reader-wlink-x,
.qm-reader-wlink:focus-within .qm-reader-wlink-x,
.qm-reader-wlink.is-invalid .qm-reader-wlink-x,
:deep(.qm-reader-hlinks:hover .qm-reader-hlink-x),
:deep(.qm-reader-hlinks:focus-within .qm-reader-hlink-x),
:deep(.qm-reader-hlink-main.is-invalid + .qm-reader-hlink-x) {
  opacity: 1;
}

.qm-reader-wlink-x:hover,
:deep(.qm-reader-hlink-x:hover) {
  background: var(--chip);
  color: var(--text);
}

:deep(.qm-reader-hlinks) {
  display: inline-flex;
  align-items: baseline;
  margin-left: 4px;
  font-size: 12px;
  font-weight: 500;
  letter-spacing: 0;
  line-height: 1;
  vertical-align: 0.06em;
}

:deep(.qm-reader-hlink-main) {
  padding: 0 1px;
  font-size: 12px;
  font-weight: 500;
}

@media (hover: none) {
  .qm-reader-wlink-x,
  :deep(.qm-reader-hlink-x) {
    opacity: 0.7;
  }
}

.qm-reader-empty,
.qm-reader-empty-inline {
  padding: 40px 16px;
  text-align: center;
  color: var(--text-3);
}

@media (max-width: 1280px) {
  .qm-reader-toc {
    width: 248px;
  }
  .qm-reader-outline {
    width: 252px;
  }
}

@media (max-width: 1023px) {
  .qm-reader-toc-scrim {
    position: fixed;
    inset: 56px 0 0 0;
    z-index: 55;
    background: var(--scrim);
  }
  .qm-reader-outline {
    position: fixed;
    top: 56px;
    right: 0;
    bottom: 0;
    z-index: 60;
    width: min(300px, 86vw);
    padding-bottom: env(safe-area-inset-bottom);
    box-shadow: var(--float-shadow);
    transform: translateX(0);
    transition: transform var(--dur-layout) var(--ease), visibility 0s;
  }
  .qm-reader-outline.is-collapsed {
    transform: translateX(100%);
    width: min(300px, 86vw);
    opacity: 1;
    border-left-color: var(--line);
    visibility: hidden;
    transition: transform var(--dur-layout) var(--ease), visibility 0s linear var(--dur-layout);
  }
}

@media (max-width: 767px) {
  .qm-reader-toolbar {
    flex: none;
    flex-wrap: nowrap;
    gap: 6px;
    padding: 0 10px;
    background: var(--surface);
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .qm-reader-toolbar::-webkit-scrollbar {
    display: none;
  }
  .qm-reader-toolbar :deep(.qm-btn) {
    flex: none;
    min-height: 32px;
    padding: 0 8px;
    font-size: 11.5px;
  }
  .qm-reader-toolbar :deep(.qm-btn.is-icon) {
    width: 32px;
    min-width: 32px;
    padding: 0;
  }
  .qm-reader-toolbar .qm-seg {
    flex: none;
  }
  .qm-reader-crumb {
    display: none;
  }

  .qm-reader-toc {
    position: fixed;
    top: 56px;
    bottom: 0;
    left: 0;
    z-index: 60;
    width: min(300px, 84vw);
    padding-bottom: env(safe-area-inset-bottom);
    box-shadow: var(--float-shadow);
    transform: translateX(0);
    transition: transform var(--dur-layout) var(--ease), visibility 0s;
  }
  .qm-reader-toc.is-collapsed {
    transform: translateX(-100%);
    width: min(300px, 84vw);
    opacity: 1;
    border-right-color: var(--line);
    visibility: hidden;
    transition: transform var(--dur-layout) var(--ease), visibility 0s linear var(--dur-layout);
  }
  .qm-reader-toc-head {
    padding: 10px 8px;
  }
  .qm-reader-toc-ops :deep(.qm-btn.is-icon) {
    width: 32px;
    min-width: 32px;
    min-height: 32px;
  }
  .qm-reader-toc-item {
    min-height: 40px;
    font-size: 13.5px;
  }
  .qm-reader-toc-bar {
    padding: 4px 2px 0;
    min-height: 40px;
  }
  .qm-reader-toc-bar :deep(.qm-btn) {
    min-height: 36px;
    padding: 0 8px;
    font-size: 12.5px;
  }
  .qm-reader-toc-check {
    width: 18px;
    height: 18px;
  }
  .qm-reader-toc-foot {
    padding: 8px;
  }
  .qm-reader-toc-foot :deep(.qm-btn) {
    min-height: 36px;
    font-size: 12.5px;
  }
  .qm-reader-toc-more {
    width: 32px;
    height: 32px;
    font-size: 16px;
  }

  .qm-reader-sheet {
    border-radius: 12px;
  }

  .qm-stage.is-paged {
    padding: 10px 8px calc(12px + env(safe-area-inset-bottom));
  }

  .qm-reader-sheet.is-paged {
    padding: 18px 16px 12px;
  }

  .qm-reader-page-sub {
    display: none;
  }

  .qm-reader-page-btn {
    height: 36px;
    padding: 0 12px;
  }
}
</style>
