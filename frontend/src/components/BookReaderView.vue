<!-- 共享阅读器：独立作品只读展示；书内普通章可编辑，收录项按版本读取，仅允许解除引用；章节与小节可单向软链接作品。
     章节目录支持右键单条删除与多选批量删除：普通章软删进章节回收站可恢复或彻底删除，收录项直接解除收录。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import BookChapterImportDialog from './BookChapterImportDialog.vue'
import ContextMenu, { type ContextMenuItem } from './ContextMenu.vue'
import WorkLinkPicker from './WorkLinkPicker.vue'
import QmButton from './QmButton.vue'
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
/** 窄屏（< 768px）目录默认收起并改为抽屉，大纲只在宽于 960px 时可用。 */
const isNarrow = useMediaQuery('(max-width: 767px)')
const outlineAvailable = useMediaQuery('(min-width: 961px)')
const tocOpen = ref(!isNarrow.value)
const outlineOpen = ref(true)
watch(isNarrow, (narrow) => {
  tocOpen.value = !narrow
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
    stageRef.value?.scrollTo({ top: 0 })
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

function scrollToHeading(id: string): void {
  const el = stageRef.value?.querySelector<HTMLElement>(`#${CSS.escape(id)}`)
  el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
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

onMounted(() => {
  if (props.bookId) void loadBookAndSelect()
})

onBeforeUnmount(() => {
  chapterController?.abort()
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
    <p v-else>暂无正文</p>
  </div>
  <div v-else class="qm-reader-shell">
    <div
      v-if="isNarrow && tocOpen"
      class="qm-reader-toc-scrim"
      aria-hidden="true"
      @click="tocOpen = false"
    ></div>
    <!-- 左栏：全书章节目录 -->
    <aside v-show="tocOpen" class="qm-reader-toc" aria-label="书籍章节目录">
      <div class="qm-reader-toc-head">
        <strong class="qm-reader-book-name">{{ book?.title || '加载中…' }}</strong>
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
        <div v-if="!loadingBook && chapters.length" class="qm-reader-toc-bar">
          <template v-if="selecting">
            <span class="qm-reader-toc-meta">已选 {{ selectedChapterIds.length }} / {{ chapters.length }}</span>
            <div class="qm-reader-toc-bar-ops">
              <QmButton variant="text" size="sm" @click="toggleSelectAllChapters">{{ allSelected ? '取消全选' : '全选' }}</QmButton>
              <QmButton variant="text" size="sm" @click="exitSelecting">退出</QmButton>
            </div>
          </template>
          <template v-else>
            <span class="qm-reader-toc-meta">共 {{ chapters.length }} 章</span>
            <QmButton variant="text" size="sm" @click="toggleSelecting">多选</QmButton>
          </template>
        </div>

        <div v-if="loadingBook" class="qm-reader-toc-empty">加载目录…</div>
        <div v-else-if="!chapters.length" class="qm-reader-toc-empty">
          <p>暂无章节正文</p>
          <QmButton variant="primary" size="sm" @click="importOpen = true">导入文本拆章</QmButton>
          <QmButton variant="secondary" size="sm" @click="openCreateChapter">手动新建章节</QmButton>
        </div>
        <ul v-else class="qm-reader-toc-list">
          <li
            v-for="(ch, idx) in chapters"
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
            <span class="qm-reader-toc-title">{{ idx + 1 }}. {{ ch.text_id ? '↗ ' : '' }}{{ ch.title }}</span>
            <span class="qm-reader-toc-wc">{{ ch.word_count }}</span>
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
              <span class="qm-reader-toc-title">{{ ch.title }}</span>
              <span class="qm-reader-toc-wc">{{ ch.word_count }}</span>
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
        <QmTooltip text="切换章节目录">
          <QmButton
            icon-only
            size="sm"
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
        <div v-else-if="chapterDetail" class="qm-seg" role="tablist" aria-label="阅读或编辑">
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: mode === 'read' }"
            @click="mode = 'read'"
          >阅读</button>
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: mode === 'edit' }"
            @click="enterEdit"
          >编辑</button>
        </div>

        <span class="qm-spacer"></span>

        <template v-if="chapterDetail && mode === 'edit'">
          <QmButton variant="danger" size="sm" @click="removeCurrentChapter">删除本章</QmButton>
          <QmButton variant="primary" size="sm" :loading="saving" @click="saveChapter">保存章节</QmButton>
        </template>
        <QmTooltip
          v-if="chapterDetail && mode === 'read' && outlineAvailable"
          :text="outlineOpen ? '收起大纲' : '展开大纲'"
        >
          <QmButton
            icon-only
            size="sm"
            class="qm-reader-outline-toggle"
            :aria-label="outlineOpen ? '收起大纲' : '展开大纲'"
            @click="outlineOpen = !outlineOpen"
          >
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
              <path d="M10 2.8v10.4" />
            </svg>
          </QmButton>
        </QmTooltip>
      </header>

      <div ref="stageRef" class="qm-stage">
        <div v-if="loadingChapter" class="qm-reader-empty">正在加载章节正文…</div>
        <div v-else-if="!chapterDetail" class="qm-reader-empty">
          <p>请从左侧选择章节，或导入整本 `.txt` / `.md` 文本。</p>
        </div>

        <!-- 阅读态：复用 QMark 760px 纸面排版与共享 Markdown 渲染 -->
        <article v-else-if="mode === 'read'" class="qm-sheet qm-reader-sheet">
          <header class="qm-doc-head">
            <div class="qm-doc-kicker">
              <span class="qm-doc-kicker-tag">第 {{ activeIndex + 1 }} / {{ chapters.length }} 章</span>
              <span>{{ chapterDetail.word_count }} 字</span>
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

          <footer class="qm-reader-pager">
            <QmButton
              variant="secondary"
              size="md"
              :disabled="!prevChapter"
              @click="prevChapter && selectChapter(prevChapter.id)"
            >
              <span>← 上一章</span><span v-if="prevChapter" class="qm-pager-wide">：{{ prevChapter.title }}</span>
            </QmButton>
            <QmButton
              variant="secondary"
              size="md"
              :disabled="!nextChapter"
              @click="nextChapter && selectChapter(nextChapter.id)"
            >
              <span>下一章 →</span><span v-if="nextChapter" class="qm-pager-wide">：{{ nextChapter.title }}</span>
            </QmButton>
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

    <!-- 右栏：当前章页内分标题大纲 -->
    <aside
      v-if="chapterDetail && mode === 'read' && outlineOpen && renderedChapter.headings.length"
      class="qm-reader-outline"
      aria-label="页内分标题"
    >
      <div class="qm-reader-outline-head">本章标题</div>
      <ul class="qm-reader-outline-list">
        <li
          v-for="h in renderedChapter.headings"
          :key="h.id"
          class="qm-reader-outline-item"
          :style="{ paddingLeft: `${8 + (h.level - 1) * 12}px` }"
          @click="scrollToHeading(h.id)"
          @contextmenu.prevent="openHeadingLinkMenu($event, h)"
        >
          {{ h.text }}
        </li>
      </ul>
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
  background: var(--canvas-bg, var(--bg));
}

.qm-reader-toc {
  width: 260px;
  flex-shrink: 0;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.qm-reader-toc-head {
  padding: 12px 10px 8px;
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.qm-reader-book-name {
  font-size: 13px;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-toc-ops {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}

.qm-reader-toc-list {
  flex: 1;
  overflow-y: auto;
  scrollbar-gutter: stable;
  list-style: none;
  margin: 0;
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-reader-toc-item {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 13px;
}

.qm-reader-toc-item:hover {
  background: var(--line);
}

.qm-reader-toc-item.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
}

.qm-reader-toc-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-toc-wc {
  font-size: 11px;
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

.qm-reader-toc-more:hover { color: var(--text); }

.qm-reader-toc-item.has-actions:hover .qm-reader-toc-wc { opacity: 0; }

/* 无悬停设备（触屏）：操作入口常显，右侧留位避免压住字数，并取消点按后残留的悬停淡出 */
@media (hover: none), (pointer: coarse) {
  .qm-reader-toc-more { opacity: 1; width: 30px; height: 30px; font-size: 15px; }
  .qm-reader-toc-item.has-actions { padding-right: 42px; }
  .qm-reader-toc-item.has-actions:hover .qm-reader-toc-wc { opacity: 1; }
}

.qm-reader-toc-empty {
  padding: 24px 12px;
  text-align: center;
  color: var(--text-3);
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
}

/* 目录工具条：章节数/已选数与操作（多选、全选、返回目录） */
.qm-reader-toc-bar {
  padding: 6px 10px 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  min-height: 28px;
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
  padding: 8px 10px;
  border-top: 1px solid var(--line);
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

.qm-reader-center {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.qm-reader-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: var(--surface);
  border-bottom: 1px solid var(--line);
}

.qm-reader-sheet {
  width: 100%;
  max-width: 760px;
}

.qm-reader-ch-title {
  margin: 0;
  font-size: clamp(20px, 2vw, 26px);
  line-height: 1.35;
}

.qm-reader-pager {
  margin-top: 36px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  /* 章节名过长时在按钮内省略，避免两个按钮被挤成上下两行、失去左右对位 */
  flex-wrap: nowrap;
}

.qm-reader-pager .qm-btn {
  min-width: 0;
  max-width: calc(50% - 6px);
}

.qm-reader-pager :deep(.qm-btn-label) {
  min-width: 0;
  overflow: hidden;
}

.qm-reader-pager :deep(.qm-btn-label > span:first-child) {
  flex: none;
}

.qm-pager-wide {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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

.qm-reader-outline {
  width: 220px;
  flex-shrink: 0;
  background: var(--surface);
  border-left: 1px solid var(--line);
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 12px 8px;
}

.qm-reader-outline-head {
  padding: 0 8px 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-3);
}

.qm-reader-outline-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-reader-outline-item {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-outline-item:hover {
  background: var(--line);
  color: var(--text);
}

/* 章节作品软链接（文本链）：章首「另见」行与正文标题后的内联链接。
   正文内链接由 v-html 注入、不带 scoped 属性，须用 :deep 命中。 */
.qm-reader-wlinks {
  margin-top: 10px;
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

/* 标题旁槽位：h2/h3 内联跟随，字号降为 12px，不参与标题层级 */
:deep(.qm-reader-hlinks) {
  display: inline-flex;
  align-items: baseline;
  margin-left: 6px;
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

@media (max-width: 960px) {
  .qm-reader-outline {
    display: none;
  }
}

@media (max-width: 767px) {
  /* 工具栏单行：去胶囊外壳、压紧按钮，极窄屏允许内部横滚 */
  .qm-reader-toolbar {
    flex: none;
    flex-wrap: nowrap;
    gap: 6px;
    padding: 6px 10px;
    border: 0;
    border-bottom: 1px solid var(--line);
    border-radius: 0;
    background: var(--surface);
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    box-shadow: none;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .qm-reader-toolbar::-webkit-scrollbar { display: none; }
  .qm-reader-toolbar .qm-btn { flex: none; min-height: 32px; padding: 0 8px; font-size: 11.5px; }
  .qm-reader-toolbar .qm-btn.is-icon { width: 32px; min-width: 32px; padding: 0; }
  .qm-reader-toolbar .qm-seg { flex: none; }
  .qm-reader-toolbar .qm-seg-item { flex: none; min-height: 28px; padding: 0 8px; font-size: 11.5px; }

  /* 目录改为左侧抽屉：贴顶栏下缘，选中章节或点遮罩即收起 */
  .qm-reader-toc {
    position: fixed;
    top: 56px;
    bottom: 0;
    left: 0;
    z-index: 60;
    width: min(300px, 84vw);
    padding-bottom: env(safe-area-inset-bottom);
    box-shadow: var(--float-shadow);
  }
  .qm-reader-toc-scrim {
    position: fixed;
    inset: 56px 0 0 0;
    z-index: 55;
    background: var(--scrim);
  }
  .qm-reader-toc-head { padding: 10px 8px; }
  .qm-reader-toc-head .qm-btn { min-height: 32px; }
  .qm-reader-toc-item { min-height: 40px; font-size: 13.5px; }
  /* 目录多选条、回收站工具条与底部操作行抬到 36px 触控档，勾选框放大到 18px（整行仍可点选） */
  .qm-reader-toc-bar { padding: 8px 8px 0; min-height: 44px; }
  .qm-reader-toc-bar .qm-btn { min-height: 36px; padding: 0 8px; font-size: 12.5px; }
  .qm-reader-toc-check { width: 18px; height: 18px; }
  .qm-reader-toc-foot { padding: 8px; }
  .qm-reader-toc-foot .qm-btn { min-height: 36px; font-size: 12.5px; }
  .qm-reader-toc-more { width: 32px; height: 32px; font-size: 16px; }

  /* 章节翻页：窄屏隐去长章节名，只保留方向 */
  .qm-pager-wide { display: none; }
  .qm-reader-pager { margin-top: 24px; }
  .qm-reader-pager .qm-btn { flex: 1 1 0; min-width: 0; }
}
</style>
