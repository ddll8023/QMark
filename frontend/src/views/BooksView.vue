<!-- 书库主视图：侧栏提供书籍/作品/作者三目录分段切换与专题树；书籍含概览与表格/网格，作品与作者使用精简表格与右侧详情抽屉。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import BookDialog from '../components/BookDialog.vue'
import BookEditionDialog from '../components/BookEditionDialog.vue'
import BookReaderView from '../components/BookReaderView.vue'
import { roles as ROLE_LABELS } from '../api/authors'
import WorkList from '../components/WorkList.vue'
import AuthorList from '../components/AuthorList.vue'
import BookShelfDialog from '../components/BookShelfDialog.vue'
import QmButton from '../components/QmButton.vue'
import QmFilterPopover from '../components/QmFilterPopover.vue'
import QmPagination from '../components/QmPagination.vue'
import QmSelect from '../components/QmSelect.vue'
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
  openImport: () => void
  openTrash: () => void
} | null>(null)
const authorListRef = ref<{ openCreate: () => void } | null>(null)
const workShelfId = ref<number | null>(null)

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
const allCurrentChecked = computed(
  () => items.value.length > 0 && items.value.every((b) => selectedIds.value.includes(b.id)),
)

onMounted(() => {
  if (catalog.value === 'books' && entry.value && !readingBookId.value) void books.openDrawer(entry.value)
  void books.loadFacets()
  void books.loadList()
})

onBeforeUnmount(() => {
  if (keywordTimer !== null) window.clearTimeout(keywordTimer)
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
    filters.keyword = val
    void books.loadList({ targetPage: 1 })
  }, 300)
})

function toggleReadingStatusFilter(value: ReadingStatus): void {
  filters.readingStatus = filters.readingStatus === value ? null : value
  void books.loadList({ targetPage: 1 })
}

function formatWords(value: number): string {
  return value >= 10000 ? `${(value / 10000).toFixed(1)} 万` : String(value)
}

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

function isHttpUrl(url: string): boolean {
  return /^https?:\/\//i.test(url.trim())
}
</script>

<template>
  <BookReaderView
    v-if="readingBookId !== null"
    :book-id="readingBookId"
    @work="openWorkInNewTab"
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
        <div class="qm-seg qm-side-seg" role="tablist" aria-label="书库目录">
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: catalog === 'books' }"
            :aria-selected="catalog === 'books'"
            @click="chooseCatalog('books')"
          >书籍</button>
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: catalog === 'works' }"
            :aria-selected="catalog === 'works'"
            @click="chooseCatalog('works')"
          >作品</button>
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: catalog === 'authors' }"
            :aria-selected="catalog === 'authors'"
            @click="chooseCatalog('authors')"
          >作者</button>
        </div>
      </div>

      <div v-if="catalog === 'books'" class="qm-side-block">
        <div class="qm-side-head">馆藏视图</div>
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
            <span class="qm-side-name">最近在读</span>
            <span class="qm-side-tail"><span class="qm-side-count">{{ facets.reading_count }}</span></span>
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
            <span class="qm-side-name">未归入专题</span>
            <span class="qm-side-tail"><span class="qm-side-count">{{ facets.unfiled_count }}</span></span>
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
            <span class="qm-side-name">含下载地址</span>
            <span class="qm-side-tail"><span class="qm-side-count">{{ facets.download_count }}</span></span>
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
            <span class="qm-side-name">全部馆藏书目</span>
            <span class="qm-side-tail"><span class="qm-side-count">{{ facets.total_books }}</span></span>
          </li>
          <li
            class="qm-side-item"
            role="button"
            tabindex="0"
            :class="{ active: scope === 'trash' }"
            :aria-current="scope === 'trash' ? 'true' : undefined"
            @click="chooseScope('trash')"
            @keydown="onSideItemKey($event, () => chooseScope('trash'))"
          >
            <span class="qm-side-name">回收站</span>
            <span class="qm-side-tail"><span class="qm-side-count">{{ facets.deleted_count }}</span></span>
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
        <div v-if="!shelfTree.length" class="qm-side-empty">
          暂无专题，点击右上「＋」创建
        </div>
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
            <span class="qm-side-name">{{ sh.name }}</span>
            <span class="qm-side-tail">
              <span class="qm-side-count">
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

    <section class="qm-books-main">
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
          <div v-if="catalog === 'books' && !isOverview" class="qm-seg" role="tablist" aria-label="视图模式">
            <button
              type="button"
              class="qm-seg-item"
              :class="{ active: viewMode === 'table' }"
              @click="viewMode = 'table'"
            ><span class="qm-view-wide">表格盘点</span><span class="qm-view-narrow">表格</span></button>
            <button
              type="button"
              class="qm-seg-item"
              :class="{ active: viewMode === 'grid' }"
              @click="viewMode = 'grid'"
            ><span class="qm-view-wide">书架网格</span><span class="qm-view-narrow">网格</span></button>
          </div>
          <QmButton v-if="catalog === 'books'" variant="primary" size="sm" @click="openCreateBookDialog">＋ 录入新书</QmButton>
          <template v-else-if="catalog === 'works'">
            <QmButton size="sm" @click="workListRef?.openTrash()">回收站</QmButton>
            <QmButton size="sm" @click="workListRef?.openImport()">JSON 导入</QmButton>
            <QmButton variant="primary" size="sm" @click="workListRef?.openCreate()">＋ 新建作品</QmButton>
          </template>
          <template v-else-if="catalog === 'authors'">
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
        @open="books.navigate('works', $event)"
        @author="books.navigate('authors', $event)"
        @book="books.navigate('books', $event)"
        @changed="books.loadFacets()"
      />
      <AuthorList
        v-else-if="catalog === 'authors'"
        ref="authorListRef"
        :entry="entry"
        @open="books.navigate('authors', $event)"
        @work="books.navigate('works', $event)"
        @book="books.navigate('books', $event)"
        @changed="books.loadFacets()"
      />
      <template v-else>

      <div v-if="catalog === 'books' && !isOverview" class="qm-books-filterbar">
        <input
          v-model="keywordInput"
          type="search"
          class="qm-input qm-books-search"
          placeholder="搜索书名、作者、丛书、ISBN…"
          aria-label="搜索书库"
        />
        <QmFilterPopover label="筛选" :active-count="bookActiveFilterCount">
          <div class="qm-book-pop">
            <div class="qm-book-pop-field">
              <label>阅读状态</label>
              <div class="qm-seg" role="group" aria-label="阅读状态">
                <button
                  v-for="opt in STATUS_SEG_OPTIONS"
                  :key="opt.value"
                  type="button"
                  class="qm-seg-item"
                  :class="{ active: filters.readingStatus === opt.value }"
                  @click="toggleReadingStatusFilter(opt.value)"
                >{{ opt.label }}</button>
              </div>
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
        <div class="qm-seg qm-sort-seg" role="group" aria-label="排序">
          <button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'updated_at' }" @click="setSort('updated_at')">最近</button>
          <button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'title_sort' }" @click="setSort('title_sort')">书名</button>
          <button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'author_sort' }" @click="setSort('author_sort')">署名</button>
          <button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'rating' }" @click="setSort('rating')">评分</button>
        </div>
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

      <div class="qm-books-scroll">
        <!-- 态 A：馆藏概览 -->
        <div v-if="isOverview" class="qm-overview">
          <section class="qm-overview-hero">
            <div>
              <h1 class="qm-overview-title">个人书库</h1>
              <p class="qm-overview-sub">按专题浏览书籍与作品，或从作者查找著作。</p>
            </div>
            <div class="qm-overview-stats">
              <div class="qm-stat-box">
                <div class="qm-stat-num">{{ facets.total_books }}</div>
                <div class="qm-stat-label">馆藏总目</div>
              </div>
              <div class="qm-stat-box">
                <div class="qm-stat-num">{{ facets.shelves.length }}</div>
                <div class="qm-stat-label">专题书架</div>
              </div>
              <div class="qm-stat-box">
                <div class="qm-stat-num">{{ facets.unfiled_count }}</div>
                <div class="qm-stat-label">待归档</div>
              </div>
              <div class="qm-stat-box">
                <div class="qm-stat-num">{{ facets.download_count }}</div>
                <div class="qm-stat-label">含下载</div>
              </div>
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
                  <span v-else>{{ b.title.slice(0, 1) }}</span>
                </div>
                <div class="qm-reading-mini-body">
                  <div class="qm-reading-mini-title">{{ b.title }}</div>
                  <div class="qm-reading-mini-author">
                    {{ b.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
                  </div>
                  <div v-if="b.tags.length" class="qm-reading-mini-tags">
                    <span v-for="tag in b.tags.slice(0, 3)" :key="tag.id" class="qm-badge"># {{ tag.name }}</span>
                  </div>
                </div>
              </article>
            </div>
          </section>

          <section class="qm-overview-sec">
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
                  <span class="qm-shelf-card-name">{{ sh.name }}</span>
                  <span class="qm-badge">{{ sh.book_count }} 本 · {{ sh.work_count ?? 0 }} 篇</span>
                </div>
                <p class="qm-shelf-card-desc">{{ sh.description || '点击进入该专题书目盘点列表' }}</p>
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
            <div v-if="viewMode === 'table'" class="qm-table-wrap">
              <table class="qm-books-table">
                <thead>
                  <tr>
                    <th class="qm-col-check">
                      <input
                        type="checkbox"
                        :checked="allCurrentChecked"
                        aria-label="全选本页"
                        @change="books.toggleSelectAll(($event.target as HTMLInputElement).checked)"
                      />
                    </th>
                    <th class="qm-sortable" @click="toggleSort('title_sort')">
                      书名 / 作者
                      <span v-if="filters.sortBy === 'title_sort'">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                    </th>
                    <th>状态</th>
                    <th>专题</th>
                    <th>版本 · 字数</th>
                    <th class="qm-sortable" @click="toggleSort('updated_at')">
                      更新
                      <span v-if="filters.sortBy === 'updated_at'">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                    </th>
                    <th class="qm-sortable" @click="toggleSort('rating')">
                      评分
                      <span v-if="filters.sortBy === 'rating'">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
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
                      <input
                        type="checkbox"
                        :checked="selectedIds.includes(b.id)"
                        aria-label="选择书籍"
                        @change="books.toggleSelect(b.id)"
                      />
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
                <input
                  type="checkbox"
                  class="qm-grid-check"
                  :checked="selectedIds.includes(b.id)"
                  aria-label="选择书籍"
                  @click.stop
                  @change="books.toggleSelect(b.id)"
                />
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
          <header class="qm-drawer-head">
            <strong class="qm-drawer-head-title">{{ current?.title || '书籍详情' }}</strong>
            <div class="qm-drawer-head-ops">
              <template v-if="current && !current.deleted_at">
                <QmButton variant="secondary" size="sm" @click="openEditBookDialog">编辑</QmButton>
                <QmButton variant="danger" size="sm" @click="handleSoftDelete">删除</QmButton>
              </template>
              <QmButton variant="text" size="sm" @click="books.closeDrawer()">✕</QmButton>
            </div>
          </header>

          <div class="qm-drawer-body">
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

              <section class="qm-drawer-hero">
                <div class="qm-cover-lg">
                  <img v-if="current.cover_url" :src="current.cover_url" :alt="current.title" />
                  <span v-else>{{ current.title.slice(0, 1) }}</span>
                </div>
                <div class="qm-drawer-hero-info">
                  <h2 class="qm-drawer-title">{{ current.title }}</h2>
                  <p v-if="current.subtitle" class="qm-drawer-sub">{{ current.subtitle }}</p>
                  <p v-if="current.original_title" class="qm-drawer-sub">原名：{{ current.original_title }}</p>

                  <div class="qm-drawer-kvs">
                    <span v-if="current.authors.length">
                      署名：<QmButton v-for="a in current.authors" :key="a.id + a.role" variant="text"
                        @click="books.navigate('authors', a.id)">{{ a.name }}（{{ ROLE_LABELS[a.role] }}）</QmButton>
                    </span>
                    <span v-if="current.series">
                      丛书：{{ current.series }}<template v-if="current.series_index !== null"> #{{ current.series_index }}</template>
                    </span>
                    <span v-if="current.language">语种：{{ current.language }}</span>
                  </div>

                  <div v-if="current.shelves.length || current.tags.length" class="qm-drawer-chips">
                    <span v-for="sh in current.shelves" :key="`sh-${sh.id}`" class="qm-badge">
                      专题：{{ sh.name }}
                    </span>
                    <span v-for="tag in current.tags" :key="`t-${tag.id}`" class="qm-badge">
                      # {{ tag.name }}
                    </span>
                  </div>
                </div>
              </section>

              <section v-if="!current.deleted_at" class="qm-drawer-quick">
                <div class="qm-seg" role="group" aria-label="阅读状态">
                  <button
                    v-for="opt in STATUS_SEG_OPTIONS"
                    :key="opt.value"
                    type="button"
                    class="qm-seg-item"
                    :class="{ active: current.reading_status === opt.value }"
                    @click="handleStatusChange(opt.value)"
                  >{{ opt.label }}</button>
                </div>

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
                <p class="qm-drawer-desc">{{ current.description }}</p>
              </section>

              <section class="qm-drawer-sec">
                <div class="qm-drawer-sec-head">
                  <h3>书籍正文（{{ current.chapter_count }} 章 · {{ current.total_words }} 字）</h3>
                  <QmButton
                    v-if="!current.deleted_at"
                    variant="primary"
                    size="sm"
                    @click="books.openReader(current.id)"
                  >
                    {{ current.chapter_count ? '进入阅读' : '录入 / 导入正文' }}
                  </QmButton>
                </div>
                <div v-if="current.chapters.length" class="qm-drawer-ch-list">
                  <div v-for="(ch, idx) in current.chapters.slice(0, 8)" :key="ch.id" class="qm-drawer-ch-item">
                    <span>{{ idx + 1 }}. {{ ch.title }}</span>
                    <span class="qm-muted">{{ ch.word_count }} 字</span>
                  </div>
                  <div v-if="current.chapters.length > 8" class="qm-muted">
                    …共 {{ current.chapters.length }} 章，点击「进入阅读」查看全部章节
                  </div>
                </div>
                <p v-else class="qm-muted">尚未录入书籍正文，可进入阅读器手动分章录入或导入 .txt / .md 自动拆章。</p>
              </section>

              <section class="qm-drawer-sec">
                <div class="qm-drawer-sec-head">
                  <h3>版本与文件下载地址（{{ current.editions.length }}）</h3>
                  <QmButton v-if="!current.deleted_at" variant="secondary" size="sm" @click="openCreateEdition">
                    ＋ 添加版本
                  </QmButton>
                </div>
                <div v-if="!current.editions.length" class="qm-muted">暂未记录载体版本或文件下载地址</div>
                <ul v-else class="qm-edition-list">
                  <li v-for="ed in current.editions" :key="ed.id" class="qm-edition-card">
                    <div class="qm-edition-head">
                      <div class="qm-edition-title">
                        <span v-if="ed.format" class="qm-badge">{{ FORMAT_LABELS[ed.format] || ed.format }}</span>
                        <strong>{{ ed.edition_statement || '默认版本' }}</strong>
                      </div>
                      <div v-if="!current.deleted_at" class="qm-edition-ops">
                        <QmButton variant="text" size="sm" @click="openEditEdition(ed)">编辑</QmButton>
                        <QmButton variant="danger" size="sm" @click="handleDeleteEdition(ed)">删除</QmButton>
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
                      <code class="qm-edition-url">{{ ed.download_url }}</code>
                      <div class="qm-edition-dl-ops">
                        <QmButton variant="secondary" size="sm" @click="copyDownloadUrl(ed.download_url)">
                          复制
                        </QmButton>
                        <a
                          v-if="isHttpUrl(ed.download_url)"
                          :href="ed.download_url"
                          target="_blank"
                          rel="noopener noreferrer"
                          class="qm-edition-open"
                        >打开</a>
                      </div>
                    </div>
                    <p v-if="ed.download_note" class="qm-edition-note">说明：{{ ed.download_note }}</p>
                  </li>
                </ul>
              </section>
            </template>
          </div>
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
  gap: 16px;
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
  padding: 0 8px 2px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-3);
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

.qm-side-empty {
  padding: 4px 8px;
  font-size: 12px;
  color: var(--text-3);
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

.qm-side-seg .qm-seg-item {
  flex: 1;
}

.qm-side-item {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-height: 27px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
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

.qm-side-name {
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

.qm-books-search {
  width: 260px;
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
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.qm-overview-hero {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  padding: 18px 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.qm-overview-title {
  margin: 0 0 4px;
  font-size: 18px;
}

.qm-overview-sub {
  margin: 0;
  font-size: 13px;
  color: var(--text-2);
}

.qm-overview-stats {
  display: flex;
  gap: 20px;
}

.qm-stat-box {
  text-align: right;
}

.qm-stat-num {
  font-size: 20px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.qm-stat-label {
  font-size: 11.5px;
  color: var(--text-3);
}

.qm-overview-sec {
  display: flex;
  flex-direction: column;
  gap: 10px;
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
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.qm-reading-mini {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 12px 14px;
  display: flex;
  gap: 12px;
  cursor: pointer;
}

.qm-reading-mini:hover {
  border-color: var(--accent);
}

.qm-cover-sm {
  width: 44px;
  height: 60px;
  border-radius: 4px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  flex-shrink: 0;
  font-weight: 700;
  color: var(--text-2);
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

.qm-reading-mini-title {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reading-mini-author {
  font-size: 12px;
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

.qm-shelf-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(215px, 1fr));
  gap: 12px;
}

.qm-shelf-card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 14px 16px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-shelf-card:hover {
  border-color: var(--accent);
}

.qm-shelf-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.qm-shelf-card-name {
  font-weight: 600;
  font-size: 14px;
}

.qm-shelf-card-desc {
  margin: 0;
  font-size: 12px;
  color: var(--text-2);
  line-height: 1.45;
}

.qm-table-wrap {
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
  padding: 9px 12px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  vertical-align: middle;
}

.qm-books-table th {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-2);
  background: var(--surface-2);
  white-space: nowrap;
}

.qm-books-table th.qm-sortable {
  cursor: pointer;
  user-select: none;
}

.qm-books-table tbody tr:hover td {
  background: var(--surface-2);
}

.qm-books-table tbody tr.selected td {
  background: var(--accent-soft);
}

.qm-col-check {
  width: 34px;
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

.qm-table-series {
  font-size: 11.5px;
  color: var(--text-3);
  margin-top: 1px;
}

.qm-role-tag {
  font-size: 11px;
  color: var(--text-3);
  margin-left: 1px;
}

.qm-table-shelves {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.qm-books-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 14px;
}

.qm-grid-card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 12px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 7px;
  position: relative;
}

.qm-grid-card:hover {
  border-color: var(--accent);
}

.qm-grid-card.selected {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.qm-grid-check {
  position: absolute;
  top: 8px;
  right: 8px;
}

.qm-cover-md {
  height: 112px;
  border-radius: 5px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  font-size: 20px;
  font-weight: 700;
  color: var(--text-2);
  padding: 8px;
  text-align: center;
}

.qm-grid-title {
  font-weight: 600;
  font-size: 13.5px;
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

/* 右侧详情抽屉共用 tokens.css 的 .qm-book-drawer-scrim 与 .qm-book-drawer */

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
  gap: 14px;
}

.qm-cover-lg {
  width: 78px;
  height: 108px;
  border-radius: 6px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  flex-shrink: 0;
  font-size: 22px;
  font-weight: 700;
  color: var(--text-2);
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

.qm-drawer-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.qm-drawer-quick {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: var(--radius);
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.qm-rating-stars {
  display: flex;
  gap: 3px;
}

.qm-star-btn {
  border: 0;
  background: transparent;
  font-size: 17px;
  color: var(--text-3);
  cursor: pointer;
}

.qm-star-btn.active {
  color: var(--accent);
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

.qm-drawer-desc {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--text-2);
  white-space: pre-wrap;
}

.qm-drawer-ch-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px 12px;
  border-radius: var(--radius);
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.qm-drawer-ch-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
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
  padding: 10px 12px;
  border-radius: var(--radius);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 6px;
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
  gap: 6px;
  font-size: 13.5px;
}

.qm-edition-ops {
  display: flex;
  gap: 4px;
}

.qm-edition-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 12px;
  color: var(--text-2);
}

.qm-edition-dl {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 5px;
  background: var(--surface-2);
  flex-wrap: wrap;
}

.qm-edition-url {
  font-size: 11.5px;
  word-break: break-all;
}

.qm-edition-dl-ops {
  display: flex;
  align-items: center;
  gap: 8px;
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
  font-size: 12px;
  color: var(--text-2);
}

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

  .qm-books-search {
    width: 100%;
  }

  .qm-books-scroll {
    padding: 14px 12px 32px;
  }
}

/* 窄屏抽屉遮罩：只盖工作区，不挡顶部模块切换 */
.qm-books-sidebar-scrim {
  position: fixed;
  inset: 56px 0 0 0;
  z-index: 55;
  background: var(--scrim);
}

/* —— 书籍页视觉：标题层级、筛选行、表格与封面网格 —— */
.qm-books-toolbar { padding: 20px 36px 10px 24px; background: transparent; border-bottom: 0; }
.qm-books-title { margin: 0 8px 0 2px; font-size: 20px; font-weight: 600; letter-spacing: 0.01em; }
.qm-books-sub { color: var(--text-2); font-size: 11.5px; }
.qm-view-narrow { display: none; }
.qm-books-filterbar { display: flex; align-items: center; gap: 8px; padding: 0 36px 14px 24px; flex-wrap: wrap; }
.qm-books-search { width: 260px; }
.qm-sort-seg { display: inline-flex; gap: 2px; padding: 2px; border-radius: var(--radius); background: var(--chip); margin-left: 4px; }
.qm-sort-seg .qm-seg-item { border: 0; background: none; padding: 3px 10px; border-radius: 6px; color: var(--text-2); font-size: 11.5px; }
.qm-sort-seg .qm-seg-item.active { background: var(--surface); color: var(--text); font-weight: 600; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06); /* 阴影叠层字面量，按审查观察9豁免，不随主题变化 */ }
.qm-books-count { margin-left: auto; color: var(--text-2); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.qm-books-scroll { padding: 0 24px 40px; }

.qm-table-wrap { border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); overflow-x: auto; }
.qm-books-table th,
.qm-books-table td { padding: 12px 14px; }
.qm-books-table th { font-size: 11px; letter-spacing: 0.06em; color: var(--text-3); background: var(--surface-2); white-space: nowrap; }
.qm-books-table td { font-size: 13px; }
.qm-books-table tbody tr { transition: background 150ms ease; }
.qm-books-table tbody tr:hover td { background: var(--surface-2); }
.qm-books-table tbody tr.selected td { background: var(--accent-soft); }
.qm-col-check { width: 40px; }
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

.qm-books-grid { gap: 20px 18px; }
.qm-grid-card { background: none; border: 0; padding: 0; gap: 8px; }
.qm-grid-card:hover { border: 0; }
/* 卡片悬停阴影沿用中性黑叠层字面量（审查观察9豁免，明暗共用同一阴影强度） */
.qm-grid-card:hover .qm-cover-md { transform: translateY(-2px); box-shadow: 0 10px 24px rgba(0, 0, 0, 0.1); }
.qm-grid-check { top: 10px; right: 10px; z-index: 2; }
.qm-cover-md {
  position: relative; aspect-ratio: 3 / 4; height: auto; display: flex; align-items: flex-end;
  padding: 12px; border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden;
  background: linear-gradient(150deg, var(--surface-2), var(--chip));
  color: var(--text); transition: transform 150ms ease, box-shadow 150ms ease;
}
.qm-cover-md img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
/* 封面图底部渐变遮罩与叠字：针对任意封面图片的可读性叠层，与主题无关，直接使用中性黑梯度（审查观察9豁免） */
.qm-cover-md.has-cover::after { content: ""; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0) 45%, rgba(0,0,0,0.45)); }
.qm-cover-fallback { position: absolute; inset: 0; display: grid; place-items: center; font-size: 32px; color: var(--text-3); }
.qm-cover-title { position: relative; z-index: 1; font-size: 14px; font-weight: 650; line-height: 1.35; overflow-wrap: anywhere; }
.qm-cover-md.has-cover .qm-cover-title { color: var(--on-accent); text-shadow: 0 1px 4px rgba(0, 0, 0, 0.4); }
.qm-grid-title { display: none; }
.qm-grid-author { font-size: 12px; color: var(--text-2); }

.qm-stage-empty.qm-empty { padding: 72px 20px; gap: 6px; }
.qm-empty-title { margin: 0; font-size: 14px; font-weight: 600; color: var(--text); }
.qm-empty-hint { margin: 0 0 8px; max-width: 360px; font-size: 12px; line-height: 1.6; color: var(--text-3); }

@media (max-width: 767px) {
  /* 工具条单行：副标题让位，按钮与视图切换压紧字号与内边距，右侧操作在极窄屏内部横滚 */
  .qm-books-toolbar { padding: 10px 12px; gap: 8px; flex-wrap: nowrap; }
  .qm-books-tb-left { flex: 1 1 auto; min-width: 0; flex-wrap: nowrap; gap: 6px; overflow: hidden; }
  .qm-books-tb-right { flex: 0 1 auto; min-width: 0; flex-wrap: nowrap; gap: 6px; overflow-x: auto; scrollbar-width: none; }
  .qm-books-tb-right::-webkit-scrollbar { display: none; }
  .qm-books-title { margin: 0; font-size: 16px; white-space: nowrap; }
  .qm-books-sub { display: none; }
  .qm-books-toolbar .qm-btn { flex: none; min-height: 32px; padding: 0 8px; font-size: 11.5px; }
  .qm-books-toolbar .qm-btn.is-icon { width: 32px; min-width: 32px; padding: 0; }
  .qm-books-toolbar .qm-seg { flex: none; }
  .qm-books-toolbar .qm-seg-item { min-height: 32px; padding: 0 7px; font-size: 11.5px; }
  .qm-view-wide { display: none; }
  .qm-view-narrow { display: inline; }

  .qm-books-filterbar { padding: 0 14px 10px; gap: 6px; }
  .qm-sort-seg { margin-left: 0; }
  .qm-books-count { margin-left: auto; }
  .qm-batch-bar { padding: 8px 14px; }
  .qm-books-search { width: 100%; }
  .qm-books-scroll { padding: 0 14px calc(28px + env(safe-area-inset-bottom)); }

  /* 表格视图：进一步压缩行列与触控尺寸 */
  .qm-books-table th,
  .qm-books-table td { padding: 10px 8px; }
  .qm-books-table th:nth-child(3) { width: 76px; }
  .qm-books-table th:nth-child(6) { width: 80px; }
  .qm-col-check { width: 36px; }
  .qm-books-table input[type="checkbox"],
  .qm-grid-check { width: 18px; height: 18px; accent-color: var(--accent); }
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
  .qm-overview-hero { padding: 14px; }
  .qm-overview-stats { gap: 12px; flex-wrap: wrap; }
  .qm-reading-strip { grid-template-columns: minmax(0, 1fr); }
  .qm-shelf-grid { grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
  .qm-drawer-hero { gap: 10px; }
  .qm-cover-lg { width: 64px; height: 90px; }
  .qm-drawer-title { font-size: 16px; }
  .qm-drawer-sec-head { flex-wrap: wrap; gap: 6px; }
  .qm-drawer-quick { padding: 10px; gap: 8px; }
  .qm-drawer-quick .qm-seg { flex: 1 1 100%; }
  .qm-drawer-quick .qm-seg-item { min-height: 36px; }
  .qm-star-btn { width: 36px; height: 36px; padding: 0; font-size: 18px; }
  .qm-trash-banner { flex-wrap: wrap; gap: 8px; }
  .qm-edition-head { flex-wrap: wrap; }
  .qm-drawer-ch-list { padding: 8px 10px; }

  /* 侧栏抽屉行高与触控热区 */
  .qm-side-item { min-height: 40px; font-size: 13.5px; }
  .qm-side-add { min-width: 32px; min-height: 32px; }
  .qm-side-seg .qm-seg-item { min-height: 36px; }
}

/* 无悬停设备：专题编辑入口常显并让出尾部计数位置 */
@media (hover: none), (pointer: coarse) {
  .qm-side-edit { opacity: 1; width: 32px; height: 32px; }
  .qm-side-item.has-tail-action { padding-right: 34px; }
}
</style>
