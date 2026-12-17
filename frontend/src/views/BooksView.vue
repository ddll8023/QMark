<!-- 书库主视图：侧栏提供书籍/作品/作者三目录分段切换与专题树；书籍含概览与表格/网格，作品与作者支持列表/卡片双视图，作品进入独立阅读页、作者使用右侧详情抽屉。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import BookDialog from '../components/BookDialog.vue'
import BookEditionDialog from '../components/BookEditionDialog.vue'
import BookReaderView from '../components/BookReaderView.vue'
import { roles as ROLE_LABELS } from '../api/authors'
import WorkList from '../components/WorkList.vue'
import WorkReaderView from '../components/WorkReaderView.vue'
import AuthorList from '../components/AuthorList.vue'
import BookShelfDialog from '../components/BookShelfDialog.vue'
import QmButton from '../components/QmButton.vue'
import QmFilterPopover from '../components/QmFilterPopover.vue'
import QmPagination from '../components/QmPagination.vue'
import QmSelect from '../components/QmSelect.vue'
import QmSegmented from '../components/QmSegmented.vue'
import QmTooltip from '../components/QmTooltip.vue'
import {
  batchBooks,
  createBook,
  createBookEdition,
  createBookShelf,
  deleteBook,
  deleteBookEdition,
  deleteBookShelf,
  importBooks,
  purgeBook,
  restoreBook,
  updateBook,
  updateBookEdition,
  updateBookShelf,
  updateBookStatus,

  type BookCreatePayload,
  type BookEdition,
  type BookEditionInput,
  type BookImportItem,
  type BookShelf,
  type BookSortBy,
  type BookUpdatePayload,
  type ReadingStatus,
} from '../api/books'
import { messageOf } from '../api/client'
import { relativeTime } from '../utils/format'
import { useBooks, type BookScope, type Catalog } from '../composables/useBooks'
import { useMediaQuery } from '../composables/useMediaQuery'
import { requestConfirm } from '../composables/useConfirm'
import { pushToast } from '../composables/useToast'

const props = withDefaults(defineProps<{ homeToken?: number }>(), { homeToken: 0 })
const books = useBooks()
const {
  scope,
  catalog,
  entry,
  viewMode,
  readingBookId,
  filters,
  items,
  readingHighlights,
  shelfPreviews,
  total,
  page,
  pageSize,
  totalPages,
  facets,
  shelfTree,
  currentShelf,
  isOverview,
  hasActiveFacet,
  selectedIds,
  drawerOpen,
  current,
  listLoading,
  detailLoading,
  listError,
  detailError,
} = books

/** 窄屏（< 768px）侧栏改为左侧抽屉且默认收起；跨过断点时跟随展开/收起。 */
const isNarrow = useMediaQuery('(max-width: 767px)')
const sidebarOpen = ref(!isNarrow.value)
watch(isNarrow, (narrow) => {
  sidebarOpen.value = !narrow
})
const keywordInput = ref('')
let keywordTimer: number | null = null
const workListRef = ref<{
  openCreate: () => void
  openTrash: () => void
} | null>(null)
const authorListRef = ref<{ openCreate: () => void } | null>(null)
const workShelfId = ref<number | null>(null)
const workKeyword = ref('')
const authorKeyword = ref('')

const bookActiveFilterCount = computed(() => {
  let count = 0
  if (filters.readingStatus !== null) count++
  if (filters.authorId !== null) count++
  if (filters.tagId !== null) count++
  return count
})

/** 窄屏选完范围或目录后自动收起侧栏抽屉，避免继续盖住列表。 */
function chooseScope(next: BookScope): void {
  books.setScope(next)
  if (isNarrow.value) sidebarOpen.value = false
}

function chooseCatalog(target: Catalog): void {
  books.navigate(target)
  if (isNarrow.value) sidebarOpen.value = false
}

/** 目录项键盘激活：Enter / 空格等同点击；事件来自行内子按钮（如编辑专题）时不处理，避免与子按钮动作叠加。 */
function onSideItemKey(event: KeyboardEvent, run: () => void): void {
  if (event.target !== event.currentTarget) return
  if (event.key !== 'Enter' && event.key !== ' ') return
  event.preventDefault()
  run()
}

/** 作品页仅更新 workShelfId，避免调用 books.setScope 时跳回书籍目录。 */
function selectShelf(id: number | null): void {
  if (catalog.value === 'works') {
    workShelfId.value = id
    if (isNarrow.value) sidebarOpen.value = false
    return
  }
  if (id !== null) chooseScope(`shelf:${id}`)
}

/** 章节作品软链接在新标签页打开作品详情，保留当前阅读位置不被覆盖。 */
function openWorkInNewTab(workId: number): void {
  const params = new URLSearchParams({
    module: 'books',
    catalog: 'works',
    entry: String(workId),
  })
  window.open(`${window.location.pathname}?${params.toString()}`, '_blank', 'noopener,noreferrer')
}

const bookDialogOpen = ref(false)
const editingBook = ref<typeof current.value>(null)
const bookSaving = ref(false)
const bookDialogError = ref<string | null>(null)

const editionDialogOpen = ref(false)
const editingEdition = ref<BookEdition | null>(null)
const editionSaving = ref(false)
const editionDialogError = ref<string | null>(null)

const readPosEditing = ref(false)
const readPosSaving = ref(false)
const readUrlDraft = ref('')
const readLabelDraft = ref('')

/** 首个带 http(s) 在线阅读入口的版本，用作尚未记录续读位置时的默认开始阅读入口。 */
const defaultReadEntry = computed(() => {
  const editions = current.value?.editions ?? []
  return editions.find((ed) => isHttpUrl(ed.read_url)) ?? null
})

/** 已记录续读位置但当前版本入口均不匹配时提示；无版本入口或无法解析时不提示。 */
const lastReadMismatch = computed(() => {
  const book = current.value
  if (!book || !book.last_read_url) return false
  const entryUrls = book.editions.map((ed) => ed.read_url).filter((url) => isHttpUrl(url))
  if (!entryUrls.length) return false
  return !entryUrls.some((url) => sameReadSource(url, book.last_read_url))
})

const shelfDialogOpen = ref(false)
const editingShelf = ref<BookShelf | null>(null)
const shelfSaving = ref(false)
const shelfDialogError = ref<string | null>(null)

const batchTargetShelfId = ref<number | null>(null)

const STATUS_LABELS: Record<ReadingStatus, string> = {
  want_to_read: '想读',
  reading: '在读',
  read: '已读',
  on_hold: '搁置',
}



const FORMAT_LABELS: Record<string, string> = {
  paper: '纸质书',
  epub: 'EPUB',
  pdf: 'PDF',
  audio: '有声书',
  other: '其他',
}

const STATUS_SEG_OPTIONS: { value: ReadingStatus; label: string }[] = [
  { value: 'want_to_read', label: '想读' },
  { value: 'reading', label: '在读' },
  { value: 'read', label: '已读' },
  { value: 'on_hold', label: '搁置' },
]

const CATALOG_SEG_OPTIONS: { value: Catalog; label: string; id: string; controls: string }[] = [
  { value: 'books', label: '书籍', id: 'qm-books-tab-books', controls: 'qm-books-main-panel' },
  { value: 'works', label: '作品', id: 'qm-books-tab-works', controls: 'qm-books-main-panel' },
  { value: 'authors', label: '作者', id: 'qm-books-tab-authors', controls: 'qm-books-main-panel' },
]
const BOOK_VIEW_SEG_OPTIONS: { value: 'table' | 'grid'; label: string; id: string; controls: string }[] = [
  { value: 'table', label: '表格盘点', id: 'qm-books-view-table', controls: 'qm-books-list-panel' },
  { value: 'grid', label: '书架网格', id: 'qm-books-view-grid', controls: 'qm-books-list-panel' },
]
const BOOK_SORT_SEG_OPTIONS: { value: BookSortBy; label: string }[] = [
  { value: 'updated_at', label: '最近' },
  { value: 'title_sort', label: '书名' },
  { value: 'author_sort', label: '署名' },
  { value: 'rating', label: '评分' },
]

const shelfBatchOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '归入专题…' },
  ...shelfTree.value.map((s) => ({
    value: s.id as number | null,
    label: `${'· '.repeat(s.level)}${s.name}`,
  })),
])

const authorFilterOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部作者' },
  ...facets.value.authors.map((a) => ({ value: a.id as number | null, label: `${a.name} #${a.id} (${a.book_count})` })),
])

const tagFilterOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '全部标签' },
  ...facets.value.tags.map((t) => ({ value: t.id as number | null, label: `${t.name} (${t.book_count})` })),
])

const topOverviewShelves = computed(() => shelfTree.value.filter((s) => s.level <= 1))

/** 专题卡预览行文案：接口书名优先，其次专题描述，再按计数兜底；计数为零才显示「暂无收录书目」，避免把未加载误报为空。 */
function shelfPreviewText(sh: BookShelf): string {
  return (
    shelfPreviews.value[sh.id] ||
    sh.description ||
    (sh.book_count > 0 ? `${sh.book_count} 本已收录书目` : '暂无收录书目')
  )
}

function shelfPreviewEmpty(sh: BookShelf): boolean {
  return !shelfPreviews.value[sh.id] && !sh.description && sh.book_count === 0
}

/** Hero「专题书架」格无对应筛选视图：滚动定位到下方专题区（尊重 reduced-motion）。 */
function scrollToOverviewShelves(): void {
  const el = document.getElementById('qm-overview-shelves')
  if (!el) return
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  el.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' })
}
const allCurrentChecked = computed(
  () => items.value.length > 0 && items.value.every((b) => selectedIds.value.includes(b.id)),
)

onMounted(() => {
  if (catalog.value === 'books' && entry.value && !readingBookId.value) void books.openDrawer(entry.value)
  void books.loadFacets()
  void books.loadList()
  window.addEventListener('resize', onDrawerResize)
})

onBeforeUnmount(() => {
  if (keywordTimer !== null) window.clearTimeout(keywordTimer)
  window.removeEventListener('resize', onDrawerResize)
  books.dispose()
})

/** 顶部导航再次点击「书库」：退出阅读器与详情抽屉、目录切回书籍并清空筛选，回到书库模块首页。 */
function goBooksHome(): void {
  if (isNarrow.value) sidebarOpen.value = false
  if (
    catalog.value === 'books' &&
    isOverview.value &&
    readingBookId.value === null &&
    !drawerOpen.value
  ) {
    return
  }
  books.setScope('overview')
}

watch(
  () => props.homeToken,
  () => goBooksHome(),
)

watch(keywordInput, (val) => {
  if (keywordTimer !== null) window.clearTimeout(keywordTimer)
  keywordTimer = window.setTimeout(() => {
    keywordTimer = null
    if (catalog.value !== 'books') return
    filters.keyword = val
    void books.loadList({ targetPage: 1 })
  }, 300)
})

watch(
  () => filters.keyword,
  (val) => {
    if (keywordInput.value !== val) {
      if (keywordTimer !== null) {
        window.clearTimeout(keywordTimer)
        keywordTimer = null
      }
      keywordInput.value = val
    }
  },
)

watch(catalog, (next) => {
  if (next !== 'books' && keywordTimer !== null) {
    window.clearTimeout(keywordTimer)
    keywordTimer = null
  }
})

function toggleReadingStatusFilter(value: ReadingStatus): void {
  filters.readingStatus = filters.readingStatus === value ? null : value
  void books.loadList({ targetPage: 1 })
}

function formatWords(value: number): string {
  return value >= 10000 ? `${(value / 10000).toFixed(1)} 万` : String(value)
}

/** 紧凑字数：去掉「万」前空格，供章节头与底栏摘要（253.5万 字） */
function formatWordCount(value: number): string {
  return formatWords(value).replace(/\s/g, '')
}

/* —— 详情抽屉顶栏标题联动与简介折叠 —— */
const drawerBodyRef = ref<HTMLElement | null>(null)
const drawerHeadRef = ref<HTMLElement | null>(null)
const drawerHeroRef = ref<HTMLElement | null>(null)
const headScrolled = ref(false)
const descRef = ref<HTMLElement | null>(null)
const descExpanded = ref(false)
const descOverflow = ref(false)

/** Hero 滚出顶栏下沿后顶栏标题切为书名；用矩形判定避免固定像素阈值在窄屏书名换行时失准 */
function onDrawerScroll(): void {
  const hero = drawerHeroRef.value
  const head = drawerHeadRef.value
  if (!hero || !head) return
  headScrolled.value = hero.getBoundingClientRect().bottom <= head.getBoundingClientRect().bottom
}

/** 简介是否溢出 4 行：钳制态下 scrollHeight 为全文高、clientHeight 为钳制高 */
async function measureDesc(): Promise<void> {
  await nextTick()
  const el = descRef.value
  descOverflow.value = !!el && el.scrollHeight > el.clientHeight + 1
}

function onDrawerResize(): void {
  if (!descExpanded.value) void measureDesc()
}

/** 换书或新开抽屉：标题回到「书籍详情」、简介回到折叠态并重测溢出，滚动位置归零 */
watch(
  () => current.value?.id,
  () => {
    headScrolled.value = false
    descExpanded.value = false
    descOverflow.value = false
    readPosEditing.value = false
    if (drawerBodyRef.value) drawerBodyRef.value.scrollTop = 0
    void measureDesc()
  },
)

function setSort(col: BookSortBy): void {
  filters.sortBy = col
  filters.order = col === 'title_sort' || col === 'author_sort' ? 'asc' : 'desc'
  void books.loadList({ targetPage: 1 })
}

function toggleSort(col: BookSortBy): void {
  if (filters.sortBy === col) {
    filters.order = filters.order === 'asc' ? 'desc' : 'asc'
  } else {
    filters.sortBy = col
    filters.order = col === 'title_sort' || col === 'author_sort' ? 'asc' : 'desc'
  }
  void books.loadList({ targetPage: 1 })
}

function openCreateBookDialog(): void {
  editingBook.value = null
  bookDialogError.value = null
  bookDialogOpen.value = true
}

function openEditBookDialog(): void {
  if (!current.value) return
  const target = current.value
  // 编辑弹窗与详情抽屉互斥：先收起抽屉再开弹窗，避免两层 aria-modal 并存导致焦点归属不清
  books.closeDrawer()
  editingBook.value = target
  bookDialogError.value = null
  bookDialogOpen.value = true
}

/** 关闭书籍弹窗：来自详情抽屉的编辑取消后回到该书籍详情，新建/导入关闭则停留在列表。 */
function closeBookDialog(): void {
  bookDialogOpen.value = false
  const edited = editingBook.value
  if (edited) void books.openDrawer(edited.id)
}

async function handleCreateBook(payload: BookCreatePayload): Promise<void> {
  bookSaving.value = true
  bookDialogError.value = null
  try {
    const created = await createBook(payload)
    bookDialogOpen.value = false
    pushToast({ message: `已录入《${created.title}》` })
    await books.loadFacets()
    await books.loadList()
    void books.openDrawer(created.id)
  } catch (error) {
    bookDialogError.value = messageOf(error, '创建书籍失败')
  } finally {
    bookSaving.value = false
  }
}

async function handleUpdateBook(payload: BookUpdatePayload): Promise<void> {
  bookSaving.value = true
  bookDialogError.value = null
  try {
    const updated = await updateBook(payload)
    bookDialogOpen.value = false
    pushToast({ message: '已保存修改' })
    current.value = updated
    await books.loadFacets()
    await books.loadList()
    void books.openDrawer(updated.id)
  } catch (error) {
    bookDialogError.value = messageOf(error, '保存书籍失败')
  } finally {
    bookSaving.value = false
  }
}

async function handleImportBooks(importItems: BookImportItem[], skipExisting: boolean): Promise<void> {
  bookSaving.value = true
  bookDialogError.value = null
  try {
    const res = await importBooks(importItems, skipExisting)
    bookDialogOpen.value = false
    const failedText = res.failed
      .slice(0, 3)
      .map((f) => `${f.title}：${f.reason}`)
      .join('；')
    pushToast({
      message:
        `导入 ${res.imported.length} 本，跳过 ${res.skipped.length} 本，失败 ${res.failed.length} 本` +
        (failedText ? `；${failedText}${res.failed.length > 3 ? '…' : ''}` : ''),
    })
    await books.loadFacets()
    if (isOverview.value) books.setScope('all')
    else await books.loadList({ targetPage: 1 })
  } catch (error) {
    bookDialogError.value = messageOf(error, '批量导入失败')
  } finally {
    bookSaving.value = false
  }
}

async function handleStatusChange(nextStatus: ReadingStatus): Promise<void> {
  if (!current.value || current.value.deleted_at) return
  try {
    const updated = await updateBookStatus({ id: current.value.id, reading_status: nextStatus })
    current.value = updated
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '更新阅读状态失败') })
  }
}

async function handleRatingClick(star: number): Promise<void> {
  if (!current.value || current.value.deleted_at) return
  const clear = current.value.rating === star
  try {
    const updated = await updateBookStatus({
      id: current.value.id,
      rating: clear ? null : star,
      clear_rating: clear,
    })
    current.value = updated
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '更新评分失败') })
  }
}

async function handleSoftDelete(): Promise<void> {
  if (!current.value) return
  const target = current.value
  const ok = await requestConfirm({
    title: '移入回收站',
    description: `确认将《${target.title}》移入书库回收站？可随时恢复。`,
    confirmLabel: '移入回收站',
    danger: true,
  })
  if (!ok) return
  try {
    await deleteBook(target.id)
    books.closeDrawer()
    pushToast({ message: `已将《${target.title}》移入回收站` })
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '删除失败') })
  }
}

async function handleRestore(): Promise<void> {
  if (!current.value) return
  const target = current.value
  try {
    await restoreBook(target.id)
    books.closeDrawer()
    pushToast({ message: `已恢复《${target.title}》` })
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '恢复失败') })
  }
}

async function handlePurge(): Promise<void> {
  if (!current.value) return
  const target = current.value
  const ok = await requestConfirm({
    title: '彻底删除',
    description: `确认永久删除《${target.title}》及其全部版本与笔记？此操作不可撤销。`,
    confirmLabel: '彻底删除',
    danger: true,
  })
  if (!ok) return
  try {
    await purgeBook(target.id)
    books.closeDrawer()
    pushToast({ message: `已彻底删除《${target.title}》` })
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '彻底删除失败') })
  }
}

async function runBatchStatus(status: ReadingStatus): Promise<void> {
  if (!selectedIds.value.length) return
  try {
    await batchBooks({ book_ids: selectedIds.value, action: 'set_status', reading_status: status })
    pushToast({ message: `已将 ${selectedIds.value.length} 本书标记为「${STATUS_LABELS[status]}」` })
    books.clearSelection()
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '批量修改状态失败') })
  }
}

async function runBatchAddShelf(shelfId: number | null): Promise<void> {
  if (!shelfId || !selectedIds.value.length) return
  try {
    await batchBooks({ book_ids: selectedIds.value, action: 'add_shelves', shelf_ids: [shelfId] })
    pushToast({ message: `已将 ${selectedIds.value.length} 本书归入专题` })
    batchTargetShelfId.value = null
    books.clearSelection()
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '批量归入专题失败') })
  }
}

async function runBatchDeleteOrPurge(): Promise<void> {
  if (!selectedIds.value.length) return
  const isTrash = scope.value === 'trash'
  const ok = await requestConfirm({
    title: isTrash ? '批量彻底删除' : '批量移入回收站',
    description: isTrash
      ? `确认永久删除选中的 ${selectedIds.value.length} 本书？此操作不可撤销。`
      : `确认将选中的 ${selectedIds.value.length} 本书移入回收站？`,
    confirmLabel: isTrash ? '彻底删除' : '移入回收站',
    danger: true,
  })
  if (!ok) return
  try {
    await batchBooks({ book_ids: selectedIds.value, action: isTrash ? 'purge' : 'delete' })
    pushToast({ message: isTrash ? '已完成批量彻底删除' : '已批量移入回收站' })
    books.clearSelection()
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '批量操作失败') })
  }
}

async function runBatchRestore(): Promise<void> {
  if (!selectedIds.value.length) return
  try {
    await batchBooks({ book_ids: selectedIds.value, action: 'restore' })
    pushToast({ message: `已恢复 ${selectedIds.value.length} 本书` })
    books.clearSelection()
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '批量恢复失败') })
  }
}

function openCreateShelfDialog(): void {
  editingShelf.value = null
  shelfDialogError.value = null
  shelfDialogOpen.value = true
}

function openEditShelfDialog(shelf: BookShelf): void {
  editingShelf.value = shelf
  shelfDialogError.value = null
  shelfDialogOpen.value = true
}

async function handleSubmitShelf(payload: {
  id?: number
  name: string
  parent_id: number | null
  clear_parent?: boolean
  description: string
}): Promise<void> {
  shelfSaving.value = true
  shelfDialogError.value = null
  try {
    if (payload.id) {
      await updateBookShelf({
        id: payload.id,
        name: payload.name,
        parent_id: payload.parent_id,
        clear_parent: payload.clear_parent,
        description: payload.description,
      })
      pushToast({ message: '已更新专题书架' })
    } else {
      await createBookShelf({
        name: payload.name,
        parent_id: payload.parent_id,
        description: payload.description,
      })
      pushToast({ message: '已创建专题书架' })
    }
    shelfDialogOpen.value = false
    await books.loadFacets()
  } catch (error) {
    shelfDialogError.value = messageOf(error, '保存专题失败')
  } finally {
    shelfSaving.value = false
  }
}

async function handleDeleteShelf(id: number): Promise<void> {
  const ok = await requestConfirm({
    title: '删除专题书架',
    description: '书籍和作品将解除该专题归属，子专题上提，馆藏内容不删除。确认删除？',
    confirmLabel: '删除专题',
    danger: true,
  })
  if (!ok) return
  try {
    await deleteBookShelf(id)
    shelfDialogOpen.value = false
    if (scope.value === `shelf:${id}`) books.setScope('overview')
    if (workShelfId.value === id) workShelfId.value = null
    await books.loadFacets()
    pushToast({ message: '已删除专题书架' })
  } catch (error) {
    shelfDialogError.value = messageOf(error, '删除专题失败')
  }
}

function openCreateEdition(): void {
  editingEdition.value = null
  editionDialogError.value = null
  editionDialogOpen.value = true
}

function openEditEdition(edition: BookEdition): void {
  editingEdition.value = edition
  editionDialogError.value = null
  editionDialogOpen.value = true
}

async function handleSubmitEdition(
  payload: BookEditionInput & { clear_page_count?: boolean },
  editionId: number | null,
): Promise<void> {
  if (!current.value) return
  editionSaving.value = true
  editionDialogError.value = null
  try {
    if (editionId === null) {
      await createBookEdition(current.value.id, payload)
      pushToast({ message: '已添加版本记录' })
    } else {
      await updateBookEdition(editionId, payload)
      pushToast({ message: '已更新版本记录' })
    }
    editionDialogOpen.value = false
    await books.openDrawer(current.value.id)
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    editionDialogError.value = messageOf(error, '保存版本失败')
  } finally {
    editionSaving.value = false
  }
}

async function handleDeleteEdition(edition: BookEdition): Promise<void> {
  if (!current.value) return
  const ok = await requestConfirm({
    title: '删除版本',
    description: '确认删除该条版本与下载地址记录？',
    confirmLabel: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await deleteBookEdition(edition.id)
    pushToast({ message: '已删除版本记录' })
    await books.openDrawer(current.value.id)
    await books.loadFacets()
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '删除版本失败') })
  }
}

async function copyDownloadUrl(url: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(url)
    pushToast({ message: '已复制下载地址' })
  } catch {
    pushToast({ message: '复制失败，请手动选中复制' })
  }
}

async function copyReadUrl(url: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(url)
    pushToast({ message: '已复制在线阅读网址' })
  } catch {
    pushToast({ message: '复制失败，请手动选中复制' })
  }
}

function openReadPosEdit(): void {
  if (!current.value || readPosSaving.value) return
  readUrlDraft.value = current.value.last_read_url ?? ''
  readLabelDraft.value = current.value.last_read_label ?? ''
  readPosEditing.value = true
}

async function saveReadPosition(): Promise<void> {
  if (!current.value || current.value.deleted_at || readPosSaving.value) return
  const targetId = current.value.id
  readPosSaving.value = true
  try {
    const updated = await updateBook({
      id: targetId,
      last_read_url: readUrlDraft.value.trim(),
      last_read_label: readLabelDraft.value.trim(),
    })
    if (current.value?.id === targetId) {
      current.value = updated
      readPosEditing.value = false
      pushToast({ message: '已保存阅读位置' })
    }
    await books.loadList()
  } catch (error) {
    pushToast({ message: messageOf(error, '保存阅读位置失败') })
  } finally {
    readPosSaving.value = false
  }
}

function isHttpUrl(url: string): boolean {
  return /^https?:\/\//i.test(url.trim())
}

/** 提取外部阅读链接的 host 与识典古籍 bookId，用于判断续读位置与版本入口是否同源。 */
function readUrlIdentity(url: string): { host: string; bookId: string } | null {
  try {
    const parsed = new URL(url.trim())
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null
    const host = parsed.host.toLowerCase()
    let bookId = ''
    if (host.endsWith('shidianguji.com')) {
      const match = parsed.pathname.match(/^\/(?:[a-zA-Z-]{2,8}\/)?book\/([^/?#]+)/)
      if (match) bookId = match[1]
    }
    return { host, bookId }
  } catch {
    return null
  }
}

function sameReadSource(entryUrl: string, lastReadUrl: string): boolean {
  const entry = readUrlIdentity(entryUrl)
  const last = readUrlIdentity(lastReadUrl)
  if (!entry || !last) return true
  return entry.host === last.host && entry.bookId === last.bookId
}
</script>

<template>
  <BookReaderView
    v-if="readingBookId !== null"
    :book-id="readingBookId"
    @work="openWorkInNewTab"
  />

  <WorkReaderView
    v-else-if="catalog === 'works' && entry !== null"
    :work-id="entry"
    :shelves="facets.shelves"
    @back="books.navigate('works', null)"
    @author="books.navigate('authors', $event)"
    @book="books.navigate('books', $event)"
    @changed="books.loadFacets()"
  />

  <main v-else class="qm-books-shell">
    <div
      v-if="isNarrow && sidebarOpen"
      class="qm-books-sidebar-scrim"
      aria-hidden="true"
      @click="sidebarOpen = false"
    ></div>
    <aside class="qm-books-sidebar" :class="{ collapsed: !sidebarOpen }" aria-label="馆藏专题与分面">
      <div class="qm-side-seg-wrap">
        <QmSegmented
          :model-value="catalog"
          :options="CATALOG_SEG_OPTIONS"
          mode="tabs"
          label="书库目录"
          id="qm-books-catalog-tabs"
          class="qm-side-seg"
          :density="isNarrow ? 'touch' : 'regular'"
          full-width
          @update:model-value="chooseCatalog"
        />
      </div>

      <div v-if="catalog === 'books'" class="qm-side-block">
        <div class="qm-side-head qm-side-head-first">馆藏视图</div>
        <ul class="qm-side-list">
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'overview' && !hasActiveFacet }"
            :aria-current="scope === 'overview' && !hasActiveFacet ? 'true' : undefined"
            @click="chooseScope('overview')"
            @keydown="onSideItemKey($event, () => chooseScope('overview'))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg></span>
            <span class="qm-side-name">馆藏概览</span>
          </li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'reading' }"
            :aria-current="scope === 'reading' ? 'true' : undefined"
            @click="chooseScope('reading')"
            @keydown="onSideItemKey($event, () => chooseScope('reading'))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" /><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" /></svg></span>
            <span class="qm-side-name">最近在读</span>
            <span class="qm-side-tail"><span class="qm-side-count" :class="{ 'qm-side-count-zero': facets.reading_count === 0 }">{{ facets.reading_count }}</span></span>
          </li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'unfiled' }"
            :aria-current="scope === 'unfiled' ? 'true' : undefined"
            @click="chooseScope('unfiled')"
            @keydown="onSideItemKey($event, () => chooseScope('unfiled'))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12" /><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" /></svg></span>
            <span class="qm-side-name">未归入专题</span>
            <span class="qm-side-tail"><span class="qm-side-count" :class="{ 'qm-side-count-zero': facets.unfiled_count === 0 }">{{ facets.unfiled_count }}</span></span>
          </li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'download' }"
            :aria-current="scope === 'download' ? 'true' : undefined"
            @click="chooseScope('download')"
            @keydown="onSideItemKey($event, () => chooseScope('download'))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg></span>
            <span class="qm-side-name">含下载地址</span>
            <span class="qm-side-tail"><span class="qm-side-count" :class="{ 'qm-side-count-zero': facets.download_count === 0 }">{{ facets.download_count }}</span></span>
          </li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'all' }"
            :aria-current="scope === 'all' ? 'true' : undefined"
            @click="chooseScope('all')"
            @keydown="onSideItemKey($event, () => chooseScope('all'))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg></span>
            <span class="qm-side-name">全部馆藏书目</span>
            <span class="qm-side-tail"><span class="qm-side-count" :class="{ 'qm-side-count-zero': facets.total_books === 0 }">{{ facets.total_books }}</span></span>
          </li>
          <li class="qm-side-sep" aria-hidden="true"></li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'trash' }"
            :aria-current="scope === 'trash' ? 'true' : undefined"
            @click="chooseScope('trash')"
            @keydown="onSideItemKey($event, () => chooseScope('trash'))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6" /><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /></svg></span>
            <span class="qm-side-name">回收站</span>
            <span class="qm-side-tail"><span class="qm-side-count" :class="{ 'qm-side-count-zero': facets.deleted_count === 0 }">{{ facets.deleted_count }}</span></span>
          </li>
        </ul>
      </div>

      <div v-else-if="catalog === 'works'" class="qm-side-block">
        <div class="qm-side-head qm-side-head-first">作品视图</div>
        <ul class="qm-side-list">
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: workShelfId === null }"
            :aria-current="workShelfId === null ? 'true' : undefined"
            @click="selectShelf(null)"
            @keydown="onSideItemKey($event, () => selectShelf(null))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /><line x1="8" y1="13" x2="16" y2="13" /><line x1="8" y1="17" x2="13" y2="17" /></svg></span>
            <span class="qm-side-name">全部作品</span>
          </li>
          <li class="qm-side-sep" aria-hidden="true"></li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            @click="() => { workListRef?.openTrash(); if (isNarrow) sidebarOpen = false }"
            @keydown="onSideItemKey($event, () => { workListRef?.openTrash(); if (isNarrow) sidebarOpen = false })"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6" /><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /></svg></span>
            <span class="qm-side-name">回收站</span>
          </li>
        </ul>
      </div>

      <div v-else class="qm-side-block">
        <div class="qm-side-head qm-side-head-first">作者视图</div>
        <ul class="qm-side-list">
          <li
            class="qm-side-item active"
            role="button"
            tabindex="0"
            aria-current="true"
            @click="isNarrow && (sidebarOpen = false)"
            @keydown="onSideItemKey($event, () => { if (isNarrow) sidebarOpen = false })"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" /></svg></span>
            <span class="qm-side-name">全部作者</span>
          </li>
        </ul>
      </div>

      <div v-if="catalog !== 'authors'" class="qm-side-block">
        <div class="qm-side-head qm-side-head-row">
          <span>专题书架</span>
          <QmTooltip text="新建专题书架">
            <button type="button" class="qm-side-add" aria-label="新建专题书架" @click="openCreateShelfDialog">＋</button>
          </QmTooltip>
        </div>
        <button
          v-if="!shelfTree.length"
          type="button"
          class="qm-side-empty-btn"
          @click="openCreateShelfDialog"
        >＋ 新建专题书架</button>
        <ul v-else class="qm-side-list">
          <li
            v-if="catalog === 'works'"
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: workShelfId === null }"
            :aria-current="workShelfId === null ? 'true' : undefined"
            @click="selectShelf(null)"
            @keydown="onSideItemKey($event, () => selectShelf(null))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" /></svg></span>
            <span class="qm-side-name">全部专题</span>
          </li>
          <li
            v-for="sh in shelfTree"
            :key="sh.id"
            class="qm-side-item has-tail-action"
            role="button"
            tabindex="0"
            :class="{ active: catalog === 'works' ? workShelfId === sh.id : scope === `shelf:${sh.id}` }"
            :aria-current="(catalog === 'works' ? workShelfId === sh.id : scope === `shelf:${sh.id}`) ? 'true' : undefined"
            :style="{ paddingLeft: `${8 + sh.level * 14}px` }"
            @click="selectShelf(sh.id)"
            @keydown="onSideItemKey($event, () => selectShelf(sh.id))"
          >
            <span class="qm-side-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" /></svg></span>
            <span class="qm-side-name">{{ sh.name }}</span>
            <span class="qm-side-tail">
              <span class="qm-side-count" :class="{ 'qm-side-count-zero': (catalog === 'works' ? (sh.work_count ?? 0) : sh.book_count) === 0 }">
                {{ catalog === 'works' ? `${sh.work_count ?? 0} 篇` : `${sh.book_count} 本` }}
              </span>
              <QmTooltip class="qm-side-edit-tip" text="编辑专题">
                <button
                  type="button"
                  class="qm-side-edit"
                  aria-label="编辑专题"
                  @click.stop="openEditShelfDialog(sh)"
                >⋯</button>
              </QmTooltip>
            </span>
          </li>
        </ul>
      </div>
    </aside>

    <section
      id="qm-books-main-panel"
      class="qm-books-main"
      role="tabpanel"
      :aria-labelledby="catalog === 'books' ? 'qm-books-tab-books' : catalog === 'works' ? 'qm-books-tab-works' : 'qm-books-tab-authors'"
    >
      <header class="qm-books-toolbar">
        <div class="qm-books-tb-left">
          <QmTooltip :text="sidebarOpen ? '收起馆藏栏' : '展开馆藏栏'">
            <QmButton
              icon-only
              size="sm"
              :aria-label="sidebarOpen ? '收起馆藏栏' : '展开馆藏栏'"
              @click="sidebarOpen = !sidebarOpen"
            >
              <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
                <path d="M6 2.8v10.4" />
              </svg>
            </QmButton>
          </QmTooltip>

          <h1 class="qm-books-title">{{ catalog === 'books' ? '书籍' : catalog === 'works' ? '作品' : '作者' }}</h1>
          <span v-if="catalog === 'books'" class="qm-books-sub">{{ total }} 本 · 按专题与状态筛选</span>
          <span v-else-if="catalog === 'works'" class="qm-books-sub">文本单位，可被多本书收录</span>
          <span v-else class="qm-books-sub">按人查阅署名作品与书籍</span>
        </div>

        <div class="qm-books-tb-right">
          <div v-if="catalog === 'books'" class="qm-books-searchbox">
            <svg class="qm-books-search-icon" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
            <input v-model="keywordInput" type="text" class="qm-input qm-books-search" placeholder="搜索书名、作者、丛书、ISBN" aria-label="搜索书库" />
            <button v-if="keywordInput" type="button" class="qm-books-search-clear" aria-label="清除搜索" @click="keywordInput = ''">
              <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
            </button>
          </div>
          <QmSegmented
            v-if="catalog === 'books' && !isOverview"
            :model-value="viewMode"
            :options="BOOK_VIEW_SEG_OPTIONS"
            mode="tabs"
            label="视图模式"
            id="qm-books-view-tabs"
            density="compact"
            fit="content"
            @update:model-value="viewMode = $event"
          >
            <template #option="{ option }">
              <template v-if="option.value === 'table'"><span class="qm-view-wide">表格盘点</span><span class="qm-view-narrow">表格</span></template>
              <template v-else><span class="qm-view-wide">书架网格</span><span class="qm-view-narrow">网格</span></template>
            </template>
          </QmSegmented>
          <QmButton v-if="catalog === 'books'" variant="primary" size="sm" @click="openCreateBookDialog">＋ 录入新书</QmButton>
          <template v-else-if="catalog === 'works'">
            <div class="qm-books-searchbox">
              <svg class="qm-books-search-icon" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
              <input v-model="workKeyword" type="text" class="qm-input qm-books-search" placeholder="搜索篇名…" aria-label="搜索篇名" />
              <button v-if="workKeyword" type="button" class="qm-books-search-clear" aria-label="清除搜索" @click="workKeyword = ''">
                <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
              </button>
            </div>
            <QmButton size="sm" @click="workListRef?.openTrash()">回收站</QmButton>
            <QmButton variant="primary" size="sm" @click="workListRef?.openCreate()">＋ 新建作品</QmButton>
          </template>
          <template v-else-if="catalog === 'authors'">
            <div class="qm-books-searchbox">
              <svg class="qm-books-search-icon" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
              <input v-model="authorKeyword" type="text" class="qm-input qm-books-search" placeholder="搜索姓名或别名…" aria-label="搜索作者" />
              <button v-if="authorKeyword" type="button" class="qm-books-search-clear" aria-label="清除搜索" @click="authorKeyword = ''">
                <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
              </button>
            </div>
            <QmButton variant="primary" size="sm" @click="authorListRef?.openCreate()">＋ 新建作者</QmButton>
          </template>
        </div>
      </header>

      <WorkList
        v-if="catalog === 'works'"
        ref="workListRef"
        :entry="entry"
        :shelves="facets.shelves"
        :shelf-id="workShelfId"
        :keyword="workKeyword"
        @update:keyword="workKeyword = $event"
        @open="$event === null ? books.navigate('works', null) : openWorkInNewTab($event)"
        @book="books.navigate('books', $event)"
        @changed="books.loadFacets()"
      />
      <AuthorList
        v-else-if="catalog === 'authors'"
        ref="authorListRef"
        :entry="entry"
        :keyword="authorKeyword"
        @update:keyword="authorKeyword = $event"
        @open="books.navigate('authors', $event)"
        @work="books.navigate('works', $event)"
        @book="books.navigate('books', $event)"
        @changed="books.loadFacets()"
      />
      <template v-else>

      <div v-if="catalog === 'books' && !isOverview" class="qm-books-filterbar">
        <QmFilterPopover label="筛选" :active-count="bookActiveFilterCount">
          <div class="qm-book-pop">
            <div class="qm-book-pop-field">
              <label>阅读状态</label>
              <QmSegmented
                :model-value="filters.readingStatus"
                :options="STATUS_SEG_OPTIONS"
                mode="radio"
                label="阅读状态"
                @update:model-value="toggleReadingStatusFilter"
              />
            </div>
            <div v-if="facets.authors.length" class="qm-book-pop-field">
              <label>作者</label>
              <QmSelect
                v-model="filters.authorId"
                :options="authorFilterOptions"
                searchable
                aria-label="按作者筛选"
                @update:model-value="books.loadList({ targetPage: 1 })"
              />
            </div>
            <div v-if="facets.tags.length" class="qm-book-pop-field">
              <label>标签</label>
              <QmSelect
                v-model="filters.tagId"
                :options="tagFilterOptions"
                searchable
                aria-label="按标签筛选"
                @update:model-value="books.loadList({ targetPage: 1 })"
              />
            </div>
            <div v-if="bookActiveFilterCount" class="qm-book-pop-foot">
              <QmButton variant="text" size="sm" @click="books.resetFilters()">清空筛选</QmButton>
            </div>
          </div>
        </QmFilterPopover>
        <QmSegmented
          :model-value="filters.sortBy"
          :options="BOOK_SORT_SEG_OPTIONS"
          mode="radio"
          label="排序"
          class="qm-sort-seg"
          density="compact"
          fit="content"
          @update:model-value="setSort"
        />
        <span class="qm-books-count">{{ total }} 本</span>
      </div>

      <div v-if="catalog === 'books' && selectedIds.length && !isOverview" class="qm-batch-bar">
        <span>已选中 <strong>{{ selectedIds.length }}</strong> 本</span>
        <div class="qm-batch-ops">
          <template v-if="scope !== 'trash'">
            <QmButton variant="secondary" size="sm" @click="runBatchStatus('reading')">标记在读</QmButton>
            <QmButton variant="secondary" size="sm" @click="runBatchStatus('read')">标记已读</QmButton>
            <div v-if="shelfTree.length" class="qm-batch-shelf">
              <QmSelect
                v-model="batchTargetShelfId"
                :options="shelfBatchOptions"
                aria-label="批量归入专题"
                @update:model-value="runBatchAddShelf"
              />
            </div>
            <QmButton variant="danger" size="sm" @click="runBatchDeleteOrPurge">移入回收站</QmButton>
          </template>
          <template v-else>
            <QmButton variant="secondary" size="sm" @click="runBatchRestore">批量恢复</QmButton>
            <QmButton variant="danger" size="sm" @click="runBatchDeleteOrPurge">批量彻底删除</QmButton>
          </template>
          <QmButton variant="secondary" size="sm" @click="books.clearSelection">取消</QmButton>
        </div>
      </div>

      <div
        class="qm-books-scroll"
        :id="catalog === 'books' && !isOverview ? 'qm-books-list-panel' : undefined"
        :role="catalog === 'books' && !isOverview ? 'tabpanel' : undefined"
        :aria-labelledby="catalog === 'books' && !isOverview ? viewMode === 'table' ? 'qm-books-view-table' : 'qm-books-view-grid' : undefined"
      >
        <!-- 态 A：馆藏概览 -->
        <div v-if="isOverview" class="qm-overview">
          <section class="qm-overview-hero">
            <div>
              <h1 class="qm-overview-title">个人书库</h1>
              <p class="qm-overview-sub">按专题浏览书籍与作品，或从作者查找著作。</p>
            </div>
            <div class="qm-overview-stats" aria-label="馆藏统计">
              <button type="button" class="qm-stat-box" @click="chooseScope('all')">
                <span class="qm-stat-num" :class="{ 'is-zero': facets.total_books === 0 }">{{ facets.total_books }}</span>
                <span class="qm-stat-label">馆藏总目</span>
              </button>
              <button type="button" class="qm-stat-box" @click="scrollToOverviewShelves">
                <span class="qm-stat-num" :class="{ 'is-zero': facets.shelves.length === 0 }">{{ facets.shelves.length }}</span>
                <span class="qm-stat-label">专题书架</span>
              </button>
              <button type="button" class="qm-stat-box" @click="chooseScope('unfiled')">
                <span class="qm-stat-num" :class="{ 'is-zero': facets.unfiled_count === 0 }">{{ facets.unfiled_count }}</span>
                <span class="qm-stat-label">待归档</span>
              </button>
              <button type="button" class="qm-stat-box" @click="chooseScope('download')">
                <span class="qm-stat-num" :class="{ 'is-zero': facets.download_count === 0 }">{{ facets.download_count }}</span>
                <span class="qm-stat-label">含下载</span>
              </button>
            </div>
          </section>

          <section class="qm-overview-sec">
            <div class="qm-sec-head">
              <h2>正在研读（{{ facets.reading_count }}）</h2>
              <button type="button" class="qm-link-btn" @click="chooseScope('reading')">查看全部 →</button>
            </div>
            <div v-if="!readingHighlights.length" class="qm-overview-empty">
              暂无「在读」书目，可点击右上角「录入新书」开始记录。
            </div>
            <div v-else class="qm-reading-strip">
              <article
                v-for="b in readingHighlights"
                :key="b.id"
                class="qm-reading-mini"
                role="button"
                tabindex="0"
                @click="books.openDrawer(b.id)"
                @keydown="onSideItemKey($event, () => books.openDrawer(b.id))"
              >
                <div class="qm-cover-sm">
                  <img v-if="b.cover_url" :src="b.cover_url" :alt="b.title" loading="lazy" />
                  <span v-else class="qm-cover-char" aria-hidden="true">{{ b.title.slice(0, 1) }}</span>
                </div>
                <div class="qm-reading-mini-body">
                  <div class="qm-reading-mini-titlerow">
                    <QmTooltip class="qm-reading-mini-title-tip" :text="b.title">
                      <span class="qm-reading-mini-title">{{ b.title }}</span>
                    </QmTooltip>
                    <span class="qm-reading-cta" aria-hidden="true">阅读 →</span>
                  </div>
                  <div class="qm-reading-mini-author">
                    {{ b.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
                  </div>
                  <div v-if="b.tags.length || b.has_download || b.chapter_count > 0" class="qm-reading-mini-tags">
                    <span v-for="tag in b.tags.slice(0, 3)" :key="tag.id" class="qm-badge"># {{ tag.name }}</span>
                    <span v-if="b.chapter_count > 0" class="qm-badge">{{ b.chapter_count }} 章</span>
                    <span v-if="b.has_download" class="qm-badge qm-badge-download">含下载</span>
                  </div>
                </div>
              </article>
            </div>
          </section>

          <section class="qm-overview-sec" id="qm-overview-shelves">
            <div class="qm-sec-head">
              <h2>专题书架</h2>
              <button type="button" class="qm-link-btn" @click="openCreateShelfDialog">＋ 新建专题</button>
            </div>
            <div v-if="!topOverviewShelves.length" class="qm-overview-empty">
              尚未建立专题书架。建议按学科、主题或项目（如「计算机」「历史」「工具书」）组织馆藏。
            </div>
            <div v-else class="qm-shelf-grid">
              <article
                v-for="sh in topOverviewShelves"
                :key="sh.id"
                class="qm-shelf-card"
                role="button"
                tabindex="0"
                @click="chooseScope(`shelf:${sh.id}`)"
                @keydown="onSideItemKey($event, () => chooseScope(`shelf:${sh.id}`))"
              >
                <div class="qm-shelf-card-top">
                  <span class="qm-shelf-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg></span>
                  <QmTooltip class="qm-shelf-name-tip" :text="sh.name">
                    <span class="qm-shelf-card-name">{{ sh.name }}</span>
                  </QmTooltip>
                  <span class="qm-badge qm-shelf-count">{{ sh.book_count }} 本 · {{ sh.work_count ?? 0 }} 篇</span>
                </div>
                <div class="qm-shelf-preview" :class="{ 'is-empty': shelfPreviewEmpty(sh) }">
                  <QmTooltip class="qm-shelf-preview-tip" :text="shelfPreviewText(sh)">
                    <span class="qm-shelf-preview-text">{{ shelfPreviewText(sh) }}</span>
                  </QmTooltip>
                  <svg class="qm-shelf-arrow" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6" /></svg>
                </div>
              </article>
            </div>
          </section>
        </div>

        <!-- 态 B：专题 / 检索书目列表（表格或网格） -->
        <div v-else class="qm-list-stage">
          <div v-if="listLoading && !items.length" class="qm-stage-empty">正在加载书目…</div>
          <div v-else-if="listError" class="qm-stage-empty qm-stage-error">{{ listError }}</div>
          <div v-else-if="!items.length" class="qm-stage-empty qm-empty">
            <p class="qm-empty-title">{{ hasActiveFacet ? '当前条件下暂无书目' : '书库还是空的' }}</p>
            <p class="qm-empty-hint">{{ hasActiveFacet ? '调整筛选条件，或清空后重新浏览。' : '先录入一本书，正文、版本与阅读进度都在书内维护。' }}</p>
            <QmButton v-if="hasActiveFacet" variant="secondary" size="sm" @click="books.resetFilters">
              清空筛选条件
            </QmButton>
            <QmButton v-else variant="primary" size="sm" @click="openCreateBookDialog">＋ 录入新书</QmButton>
          </div>

          <template v-else>
            <div v-if="viewMode === 'table'" class="qm-books-card">
              <table class="qm-books-table">
                <thead>
                  <tr>
                    <th class="qm-col-check">
                      <button
                        type="button"
                        role="checkbox"
                        class="qm-chk"
                        :class="{ checked: allCurrentChecked }"
                        :aria-checked="allCurrentChecked"
                        aria-label="全选本页"
                        @click="books.toggleSelectAll(!allCurrentChecked)"
                      >{{ allCurrentChecked ? '✓' : '' }}</button>
                    </th>
                    <th
                      class="qm-sortable"
                      :aria-sort="filters.sortBy === 'title_sort' ? (filters.order === 'asc' ? 'ascending' : 'descending') : 'none'"
                    >
                      <button type="button" class="qm-th-sort-btn" @click="toggleSort('title_sort')">
                        <span>书名 / 作者</span>
                        <span v-if="filters.sortBy === 'title_sort'" aria-hidden="true">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                      </button>
                    </th>
                    <th>状态</th>
                    <th>专题</th>
                    <th>版本 · 字数</th>
                    <th
                      class="qm-sortable"
                      :aria-sort="filters.sortBy === 'updated_at' ? (filters.order === 'asc' ? 'ascending' : 'descending') : 'none'"
                    >
                      <button type="button" class="qm-th-sort-btn" @click="toggleSort('updated_at')">
                        <span>更新</span>
                        <span v-if="filters.sortBy === 'updated_at'" aria-hidden="true">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                      </button>
                    </th>
                    <th
                      class="qm-sortable"
                      :aria-sort="filters.sortBy === 'rating' ? (filters.order === 'asc' ? 'ascending' : 'descending') : 'none'"
                    >
                      <button type="button" class="qm-th-sort-btn" @click="toggleSort('rating')">
                        <span>评分</span>
                        <span v-if="filters.sortBy === 'rating'" aria-hidden="true">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="b in items"
                    :key="b.id"
                    :class="{ selected: selectedIds.includes(b.id) }"
                  >
                    <td>
                      <button
                        type="button"
                        role="checkbox"
                        class="qm-chk"
                        :class="{ checked: selectedIds.includes(b.id) }"
                        :aria-checked="selectedIds.includes(b.id)"
                        :aria-label="`选择 ${b.title}`"
                        @click="books.toggleSelect(b.id)"
                      >{{ selectedIds.includes(b.id) ? '✓' : '' }}</button>
                    </td>
                    <td>
                      <div class="qm-table-book">
                        <span class="qm-book-swatch" aria-hidden="true">
                          <img v-if="b.cover_url" :src="b.cover_url" :alt="b.title" loading="lazy" />
                          <template v-else>{{ b.title.slice(0, 1) }}</template>
                        </span>
                        <span class="qm-table-book-text">
                          <button type="button" class="qm-table-title-btn" @click="books.openDrawer(b.id)">
                            {{ b.title }}
                          </button>
                          <span class="qm-table-sub">
                            {{ b.authors.map((a) => a.name).join('、') || '未署作者' }}
                            <template v-if="b.series"> · {{ b.series }}<template v-if="b.series_index !== null"> #{{ b.series_index }}</template></template>
                          </span>
                        </span>
                      </div>
                    </td>
                    <td>
                      <span class="qm-status" :data-status="b.reading_status">
                        <i aria-hidden="true"></i>{{ STATUS_LABELS[b.reading_status] }}
                      </span>
                    </td>
                    <td><span class="qm-muted">{{ b.shelves.map((sh) => sh.name).join(' · ') || '—' }}</span></td>
                    <td>
                      <span class="qm-muted">
                        {{ b.chapter_count ? `${b.chapter_count} 章` : b.edition_count ? `${b.edition_count} 版` : '—' }}{{ b.total_words ? ` · ${formatWords(b.total_words)}` : '' }}
                      </span>
                    </td>
                    <td><span class="qm-muted">{{ relativeTime(b.updated_at) }}</span></td>
                    <td>{{ b.rating ? '★'.repeat(b.rating) : '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div v-else class="qm-books-grid">
              <article
                v-for="b in items"
                :key="b.id"
                class="qm-grid-card"
                role="button"
                tabindex="0"
                :class="{ selected: selectedIds.includes(b.id) }"
                @click="books.openDrawer(b.id)"
                @keydown="onSideItemKey($event, () => books.openDrawer(b.id))"
              >
                <button
                  type="button"
                  role="checkbox"
                  class="qm-chk qm-grid-check"
                  :class="{ checked: selectedIds.includes(b.id) }"
                  :aria-checked="selectedIds.includes(b.id)"
                  :aria-label="`选择 ${b.title}`"
                  @click.stop="books.toggleSelect(b.id)"
                  @keydown.stop
                >{{ selectedIds.includes(b.id) ? '✓' : '' }}</button>
                <div class="qm-cover-md" :class="{ 'has-cover': b.cover_url }">
                  <img v-if="b.cover_url" :src="b.cover_url" :alt="b.title" loading="lazy" />
                  <span v-else class="qm-cover-fallback" aria-hidden="true">{{ b.title.slice(0, 1) }}</span>
                  <span class="qm-cover-title">{{ b.title }}</span>
                </div>
                <div class="qm-grid-author">
                  {{ b.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
                </div>
                <div class="qm-grid-badges">
                  <span class="qm-badge qm-status-badge" :data-status="b.reading_status">
                    {{ STATUS_LABELS[b.reading_status] }}
                  </span>
                  <span v-if="b.has_download" class="qm-badge">含下载</span>
                </div>
              </article>
            </div>

            <footer class="qm-list-footer">
              <span class="qm-muted">共 {{ total }} 本</span>
              <QmPagination
                v-if="total > pageSize"
                :page="page"
                :total="totalPages"
                @update:page="books.setPage"
              />
            </footer>
          </template>
        </div>
      </div>
    </template>
    </section>

    <!-- 右侧按需详情抽屉 -->
    <Teleport to="body">
      <div v-if="drawerOpen" class="qm-book-drawer-scrim" @mousedown.self="books.closeDrawer()">
        <aside class="qm-book-drawer" role="dialog" aria-modal="true" aria-label="书籍详情">
          <header ref="drawerHeadRef" class="qm-drawer-head">
            <QmTooltip class="qm-drawer-head-tooltip" :text="headScrolled && current ? current.title : ''" :disabled="!headScrolled || !current">
              <strong class="qm-drawer-head-title" :class="{ 'is-scrolled': headScrolled && current }">{{ headScrolled && current ? current.title : '书籍详情' }}</strong>
            </QmTooltip>
            <div class="qm-drawer-head-ops">
              <template v-if="current && !current.deleted_at">
                <QmButton variant="secondary" size="sm" @click="openEditBookDialog">编辑</QmButton>
                <QmButton variant="danger" size="sm" class="qm-drawer-danger" @click="handleSoftDelete">删除</QmButton>
                <span class="qm-head-sep" aria-hidden="true"></span>
              </template>
              <QmButton variant="text" size="sm" class="qm-drawer-close" aria-label="关闭" @click="books.closeDrawer()">✕</QmButton>
            </div>
          </header>

          <div ref="drawerBodyRef" class="qm-drawer-body" @scroll.passive="onDrawerScroll">
            <div v-if="detailLoading && !current" class="qm-stage-empty">正在加载详情…</div>
            <div v-else-if="detailError" class="qm-stage-empty qm-stage-error">{{ detailError }}</div>
            <template v-else-if="current">
              <div v-if="current.deleted_at" class="qm-trash-banner">
                <span>该书籍当前位于回收站中</span>
                <div class="qm-trash-ops">
                  <QmButton variant="secondary" size="sm" @click="handleRestore">恢复</QmButton>
                  <QmButton variant="danger" size="sm" @click="handlePurge">彻底删除</QmButton>
                </div>
              </div>

              <section ref="drawerHeroRef" class="qm-drawer-hero">
                <div class="qm-cover-lg">
                  <img v-if="current.cover_url" :src="current.cover_url" :alt="current.title" />
                  <span v-else class="qm-cover-lg-char" aria-hidden="true">{{ current.title.slice(0, 1) }}</span>
                </div>
                <div class="qm-drawer-hero-info">
                  <h2 class="qm-drawer-title">{{ current.title }}</h2>
                  <p v-if="current.subtitle" class="qm-drawer-sub">{{ current.subtitle }}</p>
                  <p v-if="current.original_title" class="qm-drawer-sub">原名：{{ current.original_title }}</p>

                  <div class="qm-drawer-kvs">
                    <span v-if="current.authors.length">
                      <span class="qm-meta-k">署名</span><QmButton v-for="a in current.authors" :key="a.id + a.role" variant="text" class="qm-author-link"
                        @click="books.navigate('authors', a.id)">{{ a.name }}（{{ ROLE_LABELS[a.role] }}）</QmButton>
                    </span>
                    <span v-if="current.series">
                      <span class="qm-meta-k">丛书</span>{{ current.series }}<template v-if="current.series_index !== null"> #{{ current.series_index }}</template>
                    </span>
                    <span v-if="current.language"><span class="qm-meta-k">语种</span>{{ current.language }}</span>
                  </div>

                  <div v-if="current.shelves.length || current.tags.length" class="qm-drawer-chips">
                    <span v-for="sh in current.shelves" :key="`sh-${sh.id}`" class="qm-badge qm-chip-topic">
                      专题 · {{ sh.name }}
                    </span>
                    <span v-for="tag in current.tags" :key="`t-${tag.id}`" class="qm-badge">
                      # {{ tag.name }}
                    </span>
                  </div>
                </div>
              </section>

              <section v-if="!current.deleted_at" class="qm-drawer-quick">
                <QmSegmented
                  :model-value="current.reading_status"
                  :options="STATUS_SEG_OPTIONS"
                  mode="radio"
                  label="阅读状态"
                  :density="isNarrow ? 'touch' : 'regular'"
                  @update:model-value="handleStatusChange"
                />

                <div class="qm-rating-stars" role="group" aria-label="个人评分">
                  <QmTooltip
                    v-for="star in [1, 2, 3, 4, 5]"
                    :key="star"
                    :text="current.rating === star ? '再次点击取消评分' : `${star} 星`"
                  >
                    <button
                      type="button"
                      class="qm-star-btn"
                      :class="{ active: (current.rating ?? 0) >= star }"
                      :aria-label="current.rating === star ? `${star} 星，再次点击取消评分` : `${star} 星`"
                      @click="handleRatingClick(star)"
                    >★</button>
                  </QmTooltip>
                </div>
              </section>

              <section v-if="current.description" class="qm-drawer-sec">
                <h3>简介</h3>
                <div class="qm-synopsis-card">
                  <p ref="descRef" class="qm-drawer-desc" :class="{ 'is-clamped': !descExpanded }">{{ current.description }}</p>
                  <button v-if="descOverflow" type="button" class="qm-synopsis-toggle" :aria-expanded="descExpanded" @click="descExpanded = !descExpanded">
                    <span>{{ descExpanded ? '收起简介' : '展开全部' }}</span>
                    <svg class="qm-synopsis-chev" :class="{ 'is-up': descExpanded }" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
                  </button>
                </div>
              </section>

              <section class="qm-drawer-sec">
                <div class="qm-drawer-sec-head">
                  <h3>书籍正文 <span class="qm-sec-sub">{{ current.chapter_count }} 章 · {{ formatWordCount(current.total_words) }} 字</span></h3>
                  <QmButton
                    v-if="!current.deleted_at"
                    variant="secondary"
                    size="sm"
                    class="qm-chapters-all-btn"
                    @click="books.openReader(current.id)"
                  >
                    {{ current.chapter_count ? '查看全部章节' : '录入 / 导入正文' }}
                  </QmButton>
                </div>
                <div v-if="current.chapters.length" class="qm-chapters-card">
                  <button
                    v-for="(ch, idx) in current.chapters.slice(0, 8)"
                    :key="ch.id"
                    type="button"
                    class="qm-ch-row"
                    :disabled="!!ch.deleted_at"
                    @click="books.openReader(current.id)"
                  >
                    <span class="qm-ch-idx">{{ idx + 1 }}</span>
                    <QmTooltip class="qm-ch-name-tooltip" :text="ch.title">
                      <span class="qm-ch-name">{{ ch.title }}</span>
                    </QmTooltip>
                    <span class="qm-ch-words">{{ ch.word_count }} 字</span>
                  </button>
                  <button
                    v-if="current.chapters.length > 8"
                    type="button"
                    class="qm-ch-more"
                    @click="books.openReader(current.id)"
                  >
                    共 {{ current.chapters.length }} 章，点击进入阅读器查看全部 →
                  </button>
                </div>
                <p v-else class="qm-muted">尚未录入书籍正文，可进入阅读器手动分章录入或导入 .txt / .md 自动拆章。</p>
              </section>

              <section v-if="!current.deleted_at" class="qm-drawer-sec">
                <div class="qm-drawer-sec-head">
                  <h3>上次读到 <span class="qm-sec-sub">外部在线阅读</span></h3>
                  <QmButton variant="secondary" size="sm" :disabled="readPosSaving" @click="openReadPosEdit">
                    {{ current.last_read_url || current.last_read_label ? '更新位置' : '记录位置' }}
                  </QmButton>
                </div>
                <div v-if="readPosEditing" class="qm-readpos-form">
                  <label class="qm-field">
                    <span class="qm-field-label">上次读到（章节网址）</span>
                    <input
                      v-model="readUrlDraft"
                      class="qm-input"
                      maxlength="1024"
                      placeholder="https://www.shidianguji.com/zh/book/.../chapter/..."
                    />
                  </label>
                  <label class="qm-field">
                    <span class="qm-field-label">位置说明</span>
                    <input v-model="readLabelDraft" class="qm-input" maxlength="255" placeholder="如：卷五 · 汉纪七 / 读到第 12 页" />
                  </label>
                  <div class="qm-readpos-actions">
                    <QmButton variant="secondary" size="sm" @click="readPosEditing = false">取消</QmButton>
                    <QmButton variant="primary" size="sm" :loading="readPosSaving" @click="saveReadPosition">保存</QmButton>
                  </div>
                </div>
                <div v-else-if="current.last_read_url || current.last_read_label" class="qm-readpos-card">
                  <div class="qm-readpos-info">
                    <strong>{{ current.last_read_label || '已记录章节位置' }}</strong>
                    <QmTooltip v-if="current.last_read_url" class="qm-edition-url-tooltip" :text="current.last_read_url">
                      <code class="qm-edition-url">{{ current.last_read_url }}</code>
                    </QmTooltip>
                    <p v-if="lastReadMismatch" class="qm-readpos-hint">未找到匹配的版本入口，继续阅读将打开已记录的章节。</p>
                  </div>
                  <div class="qm-edition-dl-ops">
                    <QmButton v-if="current.last_read_url" variant="secondary" size="sm" class="qm-url-btn" @click="copyReadUrl(current.last_read_url)">
                      复制
                    </QmButton>
                    <a
                      v-if="isHttpUrl(current.last_read_url)"
                      :href="current.last_read_url"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="qm-edition-open qm-url-btn"
                    >继续阅读 ↗</a>
                  </div>
                </div>
                <div v-else class="qm-readpos-empty">
                  <p v-if="defaultReadEntry" class="qm-muted">尚未记录上次读到；可先打开版本入口开始阅读，再回来记录章节位置。</p>
                  <p v-else class="qm-muted">尚未记录上次读到；先在「版本与链接」添加在线阅读入口，或直接记录章节网址。</p>
                  <a
                    v-if="defaultReadEntry"
                    :href="defaultReadEntry.read_url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="qm-edition-open qm-url-btn"
                  >开始阅读 ↗</a>
                </div>
              </section>

              <section class="qm-drawer-sec">
                <div class="qm-drawer-sec-head">
                  <h3>版本与链接（{{ current.editions.length }}）</h3>
                  <QmButton v-if="!current.deleted_at" variant="secondary" size="sm" @click="openCreateEdition">
                    ＋ 添加版本
                  </QmButton>
                </div>
                <div v-if="!current.editions.length" class="qm-muted">暂未记录载体版本、下载地址或在线阅读网址</div>
                <ul v-else class="qm-edition-list">
                  <li v-for="ed in current.editions" :key="ed.id" class="qm-edition-card">
                    <div class="qm-edition-head">
                      <div class="qm-edition-title">
                        <span v-if="ed.format" class="qm-format-badge">{{ FORMAT_LABELS[ed.format] || ed.format }}</span>
                        <strong>{{ ed.edition_statement || '默认版本' }}</strong>
                      </div>
                      <div v-if="!current.deleted_at" class="qm-edition-ops">
                        <QmButton variant="text" size="sm" class="qm-edition-op" @click="openEditEdition(ed)">编辑</QmButton>
                        <QmButton variant="danger" size="sm" class="qm-edition-op qm-drawer-danger" @click="handleDeleteEdition(ed)">删除</QmButton>
                      </div>
                    </div>
                    <div class="qm-edition-meta">
                      <span v-if="ed.publisher">{{ ed.publisher }}</span>
                      <span v-if="ed.pub_date">{{ ed.pub_date }}</span>
                      <span v-if="ed.page_count">{{ ed.page_count }} 页</span>
                      <span v-if="ed.isbn13">ISBN-13: {{ ed.isbn13 }}</span>
                      <span v-else-if="ed.isbn10">ISBN-10: {{ ed.isbn10 }}</span>
                    </div>
                    <div v-if="ed.download_url" class="qm-edition-dl">
                      <QmTooltip class="qm-edition-url-tooltip" :text="ed.download_url">
                        <code class="qm-edition-url">{{ ed.download_url }}</code>
                      </QmTooltip>
                      <div class="qm-edition-dl-ops">
                        <QmButton variant="secondary" size="sm" class="qm-url-btn" @click="copyDownloadUrl(ed.download_url)">
                          复制
                        </QmButton>
                        <a
                          v-if="isHttpUrl(ed.download_url)"
                          :href="ed.download_url"
                          target="_blank"
                          rel="noopener noreferrer"
                          class="qm-edition-open qm-url-btn"
                        >打开 ↗</a>
                      </div>
                    </div>
                    <p v-if="ed.download_note" class="qm-edition-note"><span>说明</span><code class="qm-note-code">{{ ed.download_note }}</code></p>
                    <div v-if="ed.read_url" class="qm-edition-dl">
                      <QmTooltip class="qm-edition-url-tooltip" :text="ed.read_url">
                        <code class="qm-edition-url">{{ ed.read_url }}</code>
                      </QmTooltip>
                      <div class="qm-edition-dl-ops">
                        <QmButton variant="secondary" size="sm" class="qm-url-btn" @click="copyReadUrl(ed.read_url)">
                          复制
                        </QmButton>
                        <a
                          v-if="isHttpUrl(ed.read_url)"
                          :href="ed.read_url"
                          target="_blank"
                          rel="noopener noreferrer"
                          class="qm-edition-open qm-url-btn"
                        >访问入口 ↗</a>
                      </div>
                    </div>
                  </li>
                </ul>
              </section>
            </template>
          </div>

          <footer v-if="current && !current.deleted_at" class="qm-drawer-foot">
            <span class="qm-foot-meta">{{ current.chapter_count ? `${current.chapter_count} 章 · ${formatWordCount(current.total_words)} 字` : '尚未录入正文' }}</span>
            <QmButton variant="primary" size="sm" class="qm-foot-action" @click="books.openReader(current.id)">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" /><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" /></svg>
              <span>{{ current.chapter_count ? '进入阅读' : '录入 / 导入正文' }}</span>
            </QmButton>
          </footer>
        </aside>
      </div>
    </Teleport>

    <BookDialog
      :open="bookDialogOpen"
      :book="editingBook"
      :shelves="shelfTree"
      :default-shelf-id="currentShelf?.id ?? null"
      :saving="bookSaving"
      :error="bookDialogError"
      @submit-create="handleCreateBook"
      @submit-update="handleUpdateBook"
      @submit-import="handleImportBooks"
      @close="closeBookDialog"
    />

    <BookEditionDialog
      :open="editionDialogOpen"
      :edition="editingEdition"
      :saving="editionSaving"
      :error="editionDialogError"
      @submit="handleSubmitEdition"
      @close="editionDialogOpen = false"
    />

    <BookShelfDialog
      :open="shelfDialogOpen"
      :shelf="editingShelf"
      :shelves="shelfTree"
      :default-parent-id="currentShelf?.id ?? null"
      :saving="shelfSaving"
      :error="shelfDialogError"
      @submit="handleSubmitShelf"
      @delete="handleDeleteShelf"
      @close="shelfDialogOpen = false"
    />
  </main>
</template>

<style scoped>

.qm-books-shell {
  flex: 1;
  min-width: 0;
  width: 100%;
  display: flex;
  height: 100%;
  min-height: 0;
  background: var(--bg);
}

.qm-books-sidebar {
  width: 244px;
  flex-shrink: 0;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--line);
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 12px 10px 24px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-books-sidebar.collapsed {
  display: none;
}

.qm-side-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.qm-side-head {
  padding: 12px 8px 5px;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.05em;
  color: var(--text-3);
}

/* 首个分组标题紧跟分段控件，分组容器 gap 已承担上方间距，顶部只留小距（与下方分组的不对称留白成对） */
.qm-side-head-first {
  padding-top: 4px;
}

.qm-side-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qm-side-add {
  border: 0;
  background: transparent;
  color: var(--text-2);
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
  padding: 2px 0 2px 6px;
  border-radius: 4px;
}

.qm-side-add:hover {
  background: var(--line);
  color: var(--text);
}

.qm-side-empty-btn {
  width: 100%;
  padding: 8px 10px;
  border: 1px dashed var(--line-strong);
  border-radius: 8px;
  background: transparent;
  font-size: 12px;
  color: var(--text-3);
  cursor: pointer;
  text-align: center;
  transition: border-color var(--dur) var(--ease), color var(--dur) var(--ease), background var(--dur) var(--ease);
}

.qm-side-empty-btn:hover {
  border-color: var(--accent);
  color: var(--accent);
  background: var(--accent-soft);
}

.qm-side-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-side-seg-wrap {
  padding: 2px 2px 4px;
}

.qm-side-seg {
  width: 100%;
}

.qm-side-item {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-height: 32px;
  padding: 0 8px;
  border-radius: 7px;
  cursor: pointer;
  font-size: 12.5px;
  color: var(--text);
  transition: background var(--dur) var(--ease);
}

.qm-side-item:hover {
  background: var(--surface-2);
  color: var(--text);
}

/* 目录选中态：只用浅色底 + 字重，不改文字颜色、不加左侧竖条 */
.qm-side-item.active {
  background: var(--accent-soft);
  color: var(--text);
  font-weight: 600;
}

.qm-side-icon {
  display: inline-flex;
  flex: none;
  color: var(--text-3);
  transition: color var(--dur) var(--ease);
}

.qm-side-item:hover .qm-side-icon {
  color: var(--text-2);
}

.qm-side-item.active .qm-side-icon {
  color: var(--accent);
}

/* 回收站与常规馆藏视图之间的发丝线分区 */
.qm-side-sep {
  height: 1px;
  background: var(--line);
  margin: 6px 8px;
}

.qm-side-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-side-tail {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  flex-shrink: 0;
}

.qm-side-count {
  font-size: 11px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
  transition: opacity var(--dur) var(--ease);
}

/* 零计数弱化：不抢视觉焦点，选中态仍靠底色与字重表达 */
.qm-side-count-zero {
  opacity: 0.5;
}

.qm-side-item.has-tail-action:hover .qm-side-count {
  opacity: 0;
}

/* 提示组件宿主承担绝对定位：按钮悬浮在计数尾部，悬停或聚焦时由宿主内气泡给出说明 */
.qm-side-edit-tip {
  position: absolute;
  right: 4px;
  top: 50%;
  transform: translateY(-50%);
}

.qm-side-edit {
  width: 22px;
  height: 22px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
  font-size: 13px;
  opacity: 0;
  transition: opacity var(--dur) var(--ease), color var(--dur) var(--ease);
}

.qm-side-item.has-tail-action:hover .qm-side-edit,
.qm-side-edit:focus-visible {
  opacity: 1;
}

.qm-side-edit:hover {
  color: var(--text);
}

.qm-book-pop {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-book-pop-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.qm-book-pop-field label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-3);
}

.qm-book-pop-foot {
  display: flex;
  justify-content: flex-end;
  padding-top: 6px;
  border-top: 1px solid var(--line);
}

.qm-books-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.qm-books-toolbar {
  padding: 10px 18px;
  background: var(--surface);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.qm-books-tb-left,
.qm-books-tb-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.qm-books-searchbox {
  position: relative;
  display: flex;
  align-items: center;
  flex: none;
}

.qm-books-search-icon {
  position: absolute;
  left: 10px;
  color: var(--text-3);
  pointer-events: none;
}

.qm-books-search {
  width: 210px;
  height: 28px;
  padding: 0 26px 0 30px;
  font-size: 12.5px;
}

.qm-books-search-clear {
  position: absolute;
  right: 6px;
  width: 18px;
  height: 18px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--text-3);
  display: grid;
  place-items: center;
  cursor: pointer;
}

.qm-books-search-clear:hover {
  background: var(--surface-2);
  color: var(--text);
}

.qm-batch-bar {
  padding: 8px 36px 8px 24px;
  background: var(--accent-soft);
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12.5px;
}

.qm-batch-ops {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.qm-batch-shelf {
  width: 150px;
}

.qm-books-scroll {
  flex: 1;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 20px 22px 48px;
}

.qm-overview {
  width: 100%;
  max-width: 1080px;
  margin: 0 auto;
  padding: 24px 0 16px;
  display: flex;
  flex-direction: column;
  gap: 28px;
}

.qm-overview-hero {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 14px;
  box-shadow: var(--paper-shadow);
  padding: 22px 26px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.qm-overview-title {
  margin: 0 0 4px;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.025em;
}

.qm-overview-sub {
  margin: 0;
  font-size: 13px;
  color: var(--text-2);
}

.qm-overview-stats {
  display: flex;
  align-items: stretch;
  gap: 2px;
  padding: 4px;
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--surface-2);
}

.qm-stat-box {
  min-width: 84px;
  padding: 8px 14px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  text-align: center;
  transition: background var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}

.qm-stat-box:hover {
  background: var(--surface);
  box-shadow: var(--shadow-btn);
}

.qm-stat-num {
  font-size: 20px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}

.qm-stat-num.is-zero {
  color: var(--text-3);
  font-weight: 600;
}

.qm-stat-label {
  font-size: 11.5px;
  color: var(--text-2);
  white-space: nowrap;
}

.qm-overview-sec {
  display: flex;
  flex-direction: column;
  gap: 10px;
  scroll-margin-top: 16px;
}

.qm-sec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qm-sec-head h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}

/* 行内文字链接按钮：嵌在卡片标题或概览区的文案流里，尺寸随行高、不带 28px 档位与热区填充；
   与 QmButton variant="text"（独立动作按钮）分工，属审查判据 A 记录的并行文本按钮边界，不再新增同类样式 */
.qm-link-btn {
  border: 0;
  background: transparent;
  color: var(--accent);
  font-size: 12.5px;
  cursor: pointer;
}

.qm-overview-empty {
  padding: 24px 16px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  text-align: center;
  font-size: 13px;
  color: var(--text-3);
}

.qm-reading-strip {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 14px;
}

.qm-reading-mini {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow);
  padding: 16px;
  display: flex;
  gap: 15px;
  cursor: pointer;
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}

/* 研读卡悬停只轻抬与加深投影，不再用强调色描边抢边框（投影字面量沿用网格卡悬停的审查豁免口径） */
.qm-reading-mini:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.1);
}

.qm-cover-sm {
  width: 50px;
  height: 68px;
  flex: none;
  border-radius: 5px 7px 7px 5px;
  background: linear-gradient(155deg, var(--surface-2), var(--chip));
  border: 1px solid var(--line);
  /* 左侧书脊压痕：--line-strong 浅色为深色线、深色为浅色线，两主题都可见 */
  box-shadow: inset 4px 0 0 var(--line-strong), 0 2px 6px rgba(0, 0, 0, 0.05);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.qm-cover-char {
  font-family: "Songti SC", "Noto Serif SC", "STSong", Georgia, serif;
  font-size: 20px;
  font-weight: 600;
  color: var(--text);
  opacity: 0.85;
  padding-left: 3px;
}

.qm-cover-sm img,
.qm-cover-md img,
.qm-cover-lg img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.qm-reading-mini-body {
  min-width: 0;
  flex: 1;
}

.qm-reading-mini-title-tip,
.qm-shelf-name-tip,
.qm-shelf-preview-tip,
.qm-ch-name-tooltip {
  flex: 1;
  min-width: 0;
}

.qm-drawer-head-tooltip {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.qm-edition-url-tooltip {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.qm-reading-mini-titlerow {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.qm-reading-mini-title {
  flex: 1;
  min-width: 0;
  font-size: 14.5px;
  font-weight: 650;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reading-cta {
  flex: none;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--accent);
  opacity: 0;
  transition: opacity var(--dur) var(--ease);
}

.qm-reading-mini:hover .qm-reading-cta,
.qm-reading-mini:focus-visible .qm-reading-cta {
  opacity: 1;
}

.qm-reading-mini-author {
  font-size: 12.5px;
  color: var(--text-2);
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reading-mini-tags {
  display: flex;
  gap: 4px;
  margin-top: 6px;
  flex-wrap: wrap;
}

/* 研读卡标签紧凑档：高度与圆角对齐状态徽标；「含下载」走强调软底区分普通标签 */
.qm-reading-mini-tags .qm-badge {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 7px;
  border-radius: 5px;
  background: var(--surface-2);
  font-variant-numeric: tabular-nums;
}

.qm-reading-mini-tags .qm-badge-download {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 550;
}

.qm-shelf-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px;
}

.qm-shelf-card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow);
  padding: 16px 18px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}

.qm-shelf-card:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.1);
}

.qm-shelf-card-top {
  display: flex;
  align-items: center;
  gap: 10px;
}

.qm-shelf-icon {
  width: 30px;
  height: 30px;
  flex: none;
  border-radius: 8px;
  background: var(--surface-2);
  color: var(--text-2);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
}

.qm-shelf-card:hover .qm-shelf-icon {
  background: var(--accent-soft);
  color: var(--accent);
}

.qm-shelf-card-name {
  flex: 1;
  min-width: 0;
  font-weight: 650;
  font-size: 14.5px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-shelf-card-top .qm-shelf-count {
  flex: none;
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  font-variant-numeric: tabular-nums;
}

.qm-shelf-preview {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--line);
  font-size: 12px;
  color: var(--text-2);
  min-width: 0;
}

.qm-shelf-preview.is-empty {
  color: var(--text-3);
}

.qm-shelf-preview-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-shelf-arrow {
  flex: none;
  color: var(--text-3);
  transition: transform var(--dur) var(--ease), color var(--dur) var(--ease);
}

.qm-shelf-card:hover .qm-shelf-arrow {
  transform: translateX(2px);
  color: var(--accent);
}

.qm-books-card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow-x: auto;
}

.qm-books-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}

.qm-books-table th,
.qm-books-table td {
  padding: 12px 14px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  vertical-align: middle;
}

.qm-books-table th {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--text-3);
  background: var(--surface-2);
  white-space: nowrap;
}

.qm-th-sort-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 0;
  background: transparent;
  padding: 0;
  font: inherit;
  letter-spacing: inherit;
  color: inherit;
  cursor: pointer;
}
.qm-th-sort-btn:hover { color: var(--text); }

.qm-books-table tbody tr {
  transition: background 150ms ease;
}

.qm-books-table tbody tr:hover td {
  background: var(--surface-2);
}

.qm-books-table tbody tr.selected td {
  background: var(--accent-soft);
}

.qm-chk {
  display: inline-grid;
  place-items: center;
  width: 15px;
  height: 15px;
  padding: 0;
  border-radius: 4px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: var(--on-accent);
  font-size: 10px;
  line-height: 1;
  cursor: pointer;
  transition: background var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.qm-chk:hover { border-color: var(--accent); }
.qm-chk.checked { background: var(--accent); border-color: var(--accent); }

.qm-col-check {
  width: 40px;
}

/* 表格首列书名按钮：整行可点时的主入口，承担标题排版（加粗、左对齐、无内边距），不能换成 QmButton；
   与 .qm-link-btn 同属行内文本按钮边界（审查判据 A 记录） */
.qm-table-title-btn {
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text);
  text-align: left;
  cursor: pointer;
}

.qm-table-title-btn:hover {
  color: var(--accent);
  text-decoration: underline;
}

.qm-books-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 20px 18px;
}

.qm-grid-card {
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 8px;
  position: relative;
}

.qm-grid-card.selected .qm-cover-md {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-soft);
}

.qm-grid-check {
  position: absolute;
  top: 10px;
  right: 10px;
  z-index: 2;
}

.qm-cover-md {
  position: relative;
  aspect-ratio: 3 / 4;
  height: auto;
  display: flex;
  align-items: flex-end;
  padding: 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
  background: linear-gradient(150deg, var(--surface-2), var(--chip));
  color: var(--text);
  transition: transform 150ms ease, box-shadow 150ms ease;
}

.qm-grid-card:hover .qm-cover-md {
  transform: translateY(-2px);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.1);
}

.qm-cover-md img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.qm-cover-md.has-cover::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(0, 0, 0, 0) 45%, rgba(0, 0, 0, 0.45));
}

.qm-cover-fallback {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  font-size: 32px;
  color: var(--text-3);
}

.qm-cover-title {
  position: relative;
  z-index: 1;
  font-size: 14px;
  font-weight: 650;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.qm-cover-md.has-cover .qm-cover-title {
  color: var(--on-accent);
  text-shadow: 0 1px 4px rgba(0, 0, 0, 0.4);
}

.qm-grid-author {
  font-size: 12px;
  color: var(--text-2);
}

.qm-grid-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: auto;
}

.qm-list-footer {
  margin-top: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qm-badge {
  display: inline-block;
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--chip);
  color: var(--text-2);
  white-space: nowrap;
}

.qm-status-badge[data-status='reading'] {
  background: var(--accent-soft);
  color: var(--accent);
}

.qm-status-badge[data-status='read'] {
  background: var(--ok-soft);
  color: var(--ok);
}

.qm-muted {
  color: var(--text-3);
  font-size: 12.5px;
}

.qm-stage-empty {
  padding: 48px 16px;
  text-align: center;
  color: var(--text-3);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.qm-stage-error {
  color: var(--danger);
}

/* 右侧详情抽屉共用 tokens.css 的 .qm-book-drawer-scrim 与 .qm-book-drawer；以下为抽屉内 scoped 细化（选择器带 .qm-book-drawer 前缀以稳压 tokens 的同名规则） */

.qm-book-drawer .qm-drawer-head {
  height: 54px;
  padding: 0 16px 0 22px;
  background: var(--bar-bg);
  backdrop-filter: blur(20px) saturate(180%);
  -webkit-backdrop-filter: blur(20px) saturate(180%);
  border-bottom: 1px solid var(--line);
}

.qm-book-drawer .qm-drawer-head-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-2);
  transition: color var(--dur) var(--ease);
}

.qm-book-drawer .qm-drawer-head-title.is-scrolled {
  color: var(--text);
}

.qm-head-sep {
  width: 1px;
  height: 16px;
  flex: none;
  background: var(--line);
  margin: 0 2px;
}

/* 破坏性操作降噪：删除不再实心红，默认幽灵文字、悬停才显露柔红（抽屉顶栏与版本卡共用） */
.qm-book-drawer .qm-btn.qm-drawer-danger {
  background: transparent;
  border-color: transparent;
  color: var(--text-2);
  box-shadow: none;
}

.qm-book-drawer .qm-btn.qm-drawer-danger:hover:not(:disabled) {
  background: var(--danger-soft);
  border-color: transparent;
  color: var(--danger);
}

.qm-book-drawer .qm-btn.qm-drawer-close {
  color: var(--text-2);
}

.qm-book-drawer .qm-btn.qm-drawer-close:hover:not(:disabled) {
  background: var(--surface-2);
  color: var(--text);
}

.qm-trash-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-radius: var(--radius);
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 13px;
}

.qm-trash-ops {
  display: flex;
  gap: 8px;
}

.qm-drawer-hero {
  display: flex;
  align-items: flex-start;
  gap: 14px;
}

.qm-cover-lg {
  width: 68px;
  height: 92px;
  flex: none;
  border-radius: 5px 8px 8px 5px;
  background: linear-gradient(155deg, var(--surface-2), var(--chip));
  border: 1px solid var(--line);
  /* 左侧书脊压痕：--line-strong 浅色为深色线、深色为浅色线，两主题都可见（与概览研读卡同口径） */
  box-shadow: inset 5px 0 0 var(--line-strong), 0 3px 10px rgba(0, 0, 0, 0.06);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.qm-cover-lg-char {
  font-family: "Songti SC", "Noto Serif SC", "STSong", Georgia, serif;
  font-size: 26px;
  font-weight: 600;
  color: var(--text);
  opacity: 0.86;
  padding-left: 4px;
}

.qm-drawer-hero-info {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-drawer-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: -0.02em;
}

.qm-drawer-sub {
  margin: 0;
  font-size: 13px;
  color: var(--text-2);
}

.qm-drawer-kvs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-size: 12.5px;
  color: var(--text-2);
}

.qm-meta-k {
  color: var(--text-3);
  margin-right: 2px;
}

/* 署名链接收紧：去掉独立按钮的档位高与内边距，回到行内文字链接（悬停软底由 .qm-btn.text 既有规则承担） */
.qm-author-link {
  min-height: 20px;
  padding: 0 4px;
  border-radius: 4px;
  font-weight: 500;
}

.qm-drawer-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.qm-drawer-chips .qm-badge {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  background: var(--surface-2);
}

.qm-drawer-chips .qm-chip-topic {
  background: var(--accent-soft);
  color: var(--accent);
}

.qm-drawer-quick {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.qm-rating-stars {
  display: flex;
  gap: 3px;
}

.qm-star-btn {
  width: 28px;
  height: 28px;
  padding: 0;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 6px;
  background: transparent;
  font-size: 17px;
  color: var(--text-3);
  cursor: pointer;
  transition: transform var(--dur) var(--ease), color var(--dur) var(--ease), background var(--dur) var(--ease);
}

.qm-star-btn:hover {
  transform: scale(1.12);
  background: var(--surface);
}

/* 已评星用暖琥珀点亮（预览口径字面量，双主题各一档） */
.qm-star-btn.active {
  color: #f59e0b;
}

:global(html[data-theme="dark"]) .qm-star-btn.active {
  color: #fbbf24;
}

.qm-drawer-sec {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.qm-drawer-sec h3,
.qm-drawer-sec-head h3 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}

.qm-drawer-sec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qm-synopsis-card {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.qm-drawer-desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.72;
  color: var(--text-2);
  white-space: pre-wrap;
}

.qm-drawer-desc.is-clamped {
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.qm-synopsis-toggle {
  margin-top: 8px;
  margin-left: -4px;
  padding: 2px 4px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  font: inherit;
  font-size: 12px;
  font-weight: 550;
  color: var(--accent);
  display: inline-flex;
  align-items: center;
  gap: 3px;
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}

.qm-synopsis-toggle:hover {
  background: var(--accent-soft);
}

.qm-synopsis-chev {
  transition: transform var(--dur) var(--ease);
}

.qm-synopsis-chev.is-up {
  transform: rotate(180deg);
}

.qm-sec-sub {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}

.qm-sec-head .qm-chapters-all-btn {
  background: var(--accent-soft);
  color: var(--accent);
  border-color: transparent;
}

.qm-sec-head .qm-chapters-all-btn:hover:not(:disabled) {
  background: var(--accent-soft);
  color: var(--accent);
  border-color: transparent;
  filter: brightness(1.06);
}

.qm-chapters-card {
  border-radius: var(--radius-md);
  border: 1px solid var(--line);
  background: var(--surface);
  overflow: hidden;
}

.qm-ch-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 14px;
  border: 0;
  border-bottom: 1px solid var(--line);
  background: transparent;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}

.qm-ch-row:hover:not(:disabled) {
  background: var(--surface-2);
}

.qm-ch-row:disabled {
  cursor: default;
  color: var(--text-3);
}

.qm-ch-idx {
  min-width: 18px;
  font-size: 11.5px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
  text-align: right;
  flex: none;
}

.qm-ch-name {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.qm-ch-words {
  flex: none;
  font-size: 11.5px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}

.qm-ch-more {
  width: 100%;
  padding: 9px 14px;
  border: 0;
  background: var(--surface-2);
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-2);
  text-align: center;
  cursor: pointer;
  transition: color var(--dur) var(--ease), background var(--dur) var(--ease);
}

.qm-ch-more:hover {
  background: var(--accent-soft);
  color: var(--accent);
}

.qm-edition-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.qm-edition-card {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--line);
  background: var(--surface);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-edition-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.qm-edition-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 13.5px;
}

.qm-edition-title strong {
  font-weight: 650;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.qm-format-badge {
  flex: none;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 650;
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--accent-soft);
  color: var(--accent);
}

.qm-edition-ops {
  display: flex;
  gap: 4px;
  flex: none;
}

.qm-edition-ops .qm-btn {
  min-height: 24px;
  padding: 0 8px;
  border-radius: 6px;
  font-size: 12px;
}

.qm-edition-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
}

.qm-edition-meta span {
  display: inline-flex;
  align-items: center;
}

/* 元信息细点分隔：仅相邻项之间插入圆点，首项不带 */
.qm-edition-meta span + span::before {
  content: "";
  width: 3px;
  height: 3px;
  flex: none;
  border-radius: 50%;
  background: var(--line-strong);
  margin-right: 6px;
}

.qm-edition-dl {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 8px 7px 11px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  flex-wrap: wrap;
}

.qm-edition-url {
  flex: 1;
  min-width: 0;
  font-family: var(--mono);
  font-size: 12px;
  color: var(--text-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.qm-edition-dl-ops {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
}

.qm-edition-dl-ops .qm-url-btn {
  min-height: 24px;
  padding: 0 9px;
  border-radius: 6px;
  font-size: 11.5px;
  font-weight: 550;
  background: var(--surface);
}

.qm-edition-dl-ops .qm-btn.qm-url-btn:hover:not(:disabled) {
  background: var(--surface-2);
  border-color: var(--line-strong);
}

/* 「打开」为外链锚点：套用紧凑按钮外观并走强调软底，与「复制」分工 */
.qm-edition-open.qm-url-btn {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 9px;
  border-radius: 6px;
  border: 1px solid transparent;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 550;
  text-decoration: none;
}

.qm-edition-open.qm-url-btn:hover {
  text-decoration: none;
  filter: brightness(1.06);
}

.qm-edition-open {
  font-size: 12px;
  color: var(--accent);
  text-decoration: none;
}

.qm-edition-open:hover {
  text-decoration: underline;
}

.qm-edition-note {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-3);
}

.qm-note-code {
  font-family: var(--mono);
  font-size: 11.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--surface-2);
  color: var(--text);
  word-break: break-all;
}

.qm-readpos-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  padding: 9px 10px 9px 12px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.qm-readpos-info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1;
  min-width: 0;
}

.qm-readpos-info strong {
  font-size: 13px;
  font-weight: 600;
}

.qm-readpos-info .qm-edition-url {
  flex: none;
}

.qm-readpos-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.qm-readpos-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.qm-readpos-empty {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.qm-readpos-empty .qm-muted {
  margin: 0;
}

.qm-readpos-hint {
  margin: 0;
  font-size: 11.5px;
  color: var(--text-3);
}

/* 抽屉吸底主操作栏：与顶栏同毛玻璃层，左侧章节/字数摘要、右侧进入阅读；安全区让位给全面屏手势条 */
.qm-drawer-foot {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 20px calc(12px + env(safe-area-inset-bottom));
  border-top: 1px solid var(--line);
  background: var(--bar-bg);
  backdrop-filter: blur(20px) saturate(180%);
  -webkit-backdrop-filter: blur(20px) saturate(180%);
}

.qm-foot-meta {
  min-width: 0;
  font-size: 12px;
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-foot-action {
  flex: none;
}

@media (prefers-reduced-transparency: reduce) {
  .qm-book-drawer .qm-drawer-head,
  .qm-drawer-foot {
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    background: var(--surface);
  }
}

/* 窄屏抽屉遮罩：只盖工作区，不挡顶部模块切换 */
.qm-books-sidebar-scrim {
  position: fixed;
  inset: 56px 0 0 0;
  z-index: 55;
  background: var(--scrim);
}

/* —— 书籍页视觉：标题层级、筛选行与表格列宽 —— */
.qm-books-toolbar { padding: 8px 36px 8px 24px; background: var(--bar-bg); backdrop-filter: blur(20px) saturate(180%); -webkit-backdrop-filter: blur(20px) saturate(180%); border-bottom: 1px solid var(--line); }
@media (prefers-reduced-transparency: reduce) {
  .qm-books-toolbar { backdrop-filter: none; -webkit-backdrop-filter: none; background: var(--surface); }
}
.qm-books-title { margin: 0 8px 0 2px; font-size: 20px; font-weight: 600; letter-spacing: 0.01em; }
.qm-books-sub { color: var(--text-2); font-size: 11.5px; }
.qm-view-narrow { display: none; }
.qm-books-filterbar { display: flex; align-items: center; gap: 8px; padding: 12px 36px 14px 24px; flex-wrap: wrap; }
.qm-books-search { width: 210px; }
.qm-sort-seg { margin-left: 4px; }
.qm-books-count { margin-left: auto; color: var(--text-2); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.qm-books-scroll { padding: 0 24px 40px; }

.qm-books-table th:nth-child(3) { width: 104px; }
.qm-books-table th:nth-child(4) { width: 150px; }
.qm-books-table th:nth-child(5) { width: 140px; }
.qm-books-table th:nth-child(6) { width: 96px; }
.qm-books-table th:nth-child(7) { width: 84px; }
.qm-table-book { display: flex; align-items: center; gap: 12px; min-width: 0; }
.qm-book-swatch {
  width: 30px; height: 40px; flex: none; overflow: hidden; display: grid; place-items: center;
  border: 1px solid var(--line); border-radius: 6px; background: var(--surface-2);
  color: var(--text-3); font-size: 12px;
}
.qm-book-swatch img { width: 100%; height: 100%; object-fit: cover; }
.qm-table-book-text { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.qm-table-sub { color: var(--text-2); font-size: 11.5px; }
.qm-status { display: inline-flex; align-items: center; gap: 6px; color: var(--text-2); font-size: 12px; }
.qm-status i { width: 6px; height: 6px; border-radius: 50%; background: var(--text-3); }
.qm-status[data-status="reading"] i { background: var(--accent); }
.qm-status[data-status="read"] i { background: var(--ok); }

.qm-stage-empty.qm-empty { padding: 72px 20px; gap: 6px; }
.qm-empty-title { margin: 0; font-size: 14px; font-weight: 600; color: var(--text); }
.qm-empty-hint { margin: 0 0 8px; max-width: 360px; font-size: 12px; line-height: 1.6; color: var(--text-3); }

@media (max-width: 767px) {
  .qm-books-sidebar {
    position: fixed;
    top: 56px;
    bottom: 0;
    left: 0;
    z-index: 60;
    width: min(296px, 84vw);
    padding-bottom: calc(24px + env(safe-area-inset-bottom));
    box-shadow: var(--float-shadow);
  }

  /* 工具条单行：副标题让位，按钮与视图切换压紧字号与内边距，右侧操作在极窄屏内部横滚 */
  .qm-books-toolbar { padding: 8px 12px; gap: 8px; flex-wrap: nowrap; }
  .qm-books-tb-left { flex: 1 1 auto; min-width: 0; flex-wrap: nowrap; gap: 6px; overflow: hidden; }
  .qm-books-tb-right { flex: 0 1 auto; min-width: 0; flex-wrap: nowrap; gap: 6px; overflow-x: auto; scrollbar-width: none; }
  .qm-books-tb-right::-webkit-scrollbar { display: none; }
  .qm-books-title { margin: 0; font-size: 16px; white-space: nowrap; }
  .qm-books-sub { display: none; }
  .qm-books-toolbar .qm-btn { flex: none; min-height: 32px; padding: 0 8px; font-size: 11.5px; }
  .qm-books-toolbar .qm-btn.is-icon { width: 32px; min-width: 32px; padding: 0; }
  .qm-books-toolbar .qm-seg { flex: none; }
  .qm-view-wide { display: none; }
  .qm-view-narrow { display: inline; }

  .qm-books-filterbar { padding: 10px 14px; gap: 6px; }
  .qm-sort-seg { margin-left: 0; }
  .qm-books-count { margin-left: auto; }
  .qm-batch-bar { padding: 8px 14px; }
  .qm-books-search { width: 132px; height: 32px; }
  .qm-books-scroll { padding: 0 14px calc(28px + env(safe-area-inset-bottom)); }

  /* 表格视图：进一步压缩行列与触控尺寸 */
  .qm-books-table th,
  .qm-books-table td { padding: 10px 8px; }
  .qm-books-table th:nth-child(3) { width: 76px; }
  .qm-books-table th:nth-child(6) { width: 80px; }
  .qm-col-check { width: 36px; }
  .qm-chk,
  .qm-grid-check { width: 18px; height: 18px; }
  .qm-books-table th:nth-child(4),
  .qm-books-table td:nth-child(4),
  .qm-books-table th:nth-child(5),
  .qm-books-table td:nth-child(5),
  .qm-books-table th:nth-child(7),
  .qm-books-table td:nth-child(7) { display: none; }

  /* 封面网格：两列紧凑封面，替代单列满屏大图 */
  .qm-books-grid { grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap: 16px 12px; }
  .qm-cover-md { padding: 8px; }
  .qm-cover-title { font-size: 12px; }
  .qm-cover-fallback { font-size: 24px; }
  .qm-grid-author { font-size: 11px; line-height: 1.4; }

  /* 概览与详情抽屉 */
  .qm-overview { padding-top: 16px; }
  .qm-overview-hero { padding: 14px; }
  .qm-overview-stats { width: 100%; }
  .qm-stat-box { flex: 1; min-width: 0; padding: 8px 6px; }
  .qm-reading-strip { grid-template-columns: minmax(0, 1fr); }
  .qm-shelf-grid { grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
  .qm-drawer-hero { gap: 10px; }
  .qm-cover-lg { width: 68px; height: 92px; }
  .qm-drawer-title { font-size: 16px; }
  .qm-drawer-sec-head { flex-wrap: wrap; gap: 6px; }
  .qm-drawer-quick { padding: 10px; gap: 8px; }
  .qm-drawer-quick .qm-seg { flex: 1 1 100%; }
  .qm-star-btn { width: 36px; height: 36px; padding: 0; font-size: 18px; }
  .qm-trash-banner { flex-wrap: wrap; gap: 8px; }
  .qm-edition-head { flex-wrap: wrap; }
  .qm-ch-row { padding-left: 10px; padding-right: 10px; }
  /* 底栏已承担安全区让位，正文底部不再叠加 tokens 的安全区内边距 */
  .qm-book-drawer .qm-drawer-body { padding-bottom: 24px; }

  /* 侧栏抽屉行高与触控热区 */
  .qm-side-item { min-height: 40px; font-size: 13.5px; }
  .qm-side-add { min-width: 32px; min-height: 32px; }
}

/* 无悬停设备：专题编辑入口常显并让出尾部计数位置 */
@media (hover: none), (pointer: coarse) {
  .qm-side-edit { opacity: 1; width: 32px; height: 32px; }
  .qm-side-item.has-tail-action { padding-right: 34px; }
}
</style>
