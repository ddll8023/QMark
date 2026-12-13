<!-- 书库主视图：默认显示馆藏概览；书籍使用专题栏、列表与详情抽屉，作品和作者各有独立目录。 -->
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
import QmPagination from '../components/QmPagination.vue'
import QmSelect from '../components/QmSelect.vue'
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
import { useBooks } from '../composables/useBooks'
import { requestConfirm } from '../composables/useConfirm'
import { pushToast } from '../composables/useToast'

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

const sidebarOpen = ref(true)
const keywordInput = ref('')
let keywordTimer: number | null = null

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
  editingBook.value = current.value
  bookDialogError.value = null
  bookDialogOpen.value = true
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
    pushToast({
      message: `导入 ${res.imported.length} 本，跳过 ${res.skipped.length} 本，失败 ${res.failed.length} 本`,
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
    @back="books.closeReader"
  />

  <!-- 作品与作者共用书库内部导航，详情编号由 useBooks 恢复。 -->
  <main v-else-if="catalog !== 'books'" class="catalog-pane">
    <nav class="qm-books-toolbar" aria-label="书库视图">
      <QmButton @click="books.navigate('books')">← 返回书籍</QmButton>
      <div class="qm-seg">
        <button class="qm-seg-item" :class="{ active: catalog === 'works' }" @click="books.navigate('works')">作品</button>
        <button class="qm-seg-item" :class="{ active: catalog === 'authors' }" @click="books.navigate('authors')">作者</button>
      </div>
    </nav>
    <div class="catalog-content">
      <WorkList v-if="catalog === 'works'" :entry="entry" :shelves="facets.shelves" :shelf-id="scope.startsWith('shelf:') ? Number(scope.slice(6)) : null"
        @open="books.navigate('works', $event)" @author="books.navigate('authors', $event)"
        @book="books.navigate('books', $event)" @changed="books.loadFacets()" />
      <AuthorList v-else :entry="entry" @open="books.navigate('authors', $event)"
        @work="books.navigate('works', $event)" @book="books.navigate('books', $event)" @changed="books.loadFacets()" />
    </div>
  </main>

  <main v-else class="qm-books-shell">
    <aside class="qm-books-sidebar" :class="{ collapsed: !sidebarOpen }" aria-label="馆藏专题与分面">
      <div class="qm-side-block">
        <div class="qm-side-head">馆藏视图</div>
        <ul class="qm-side-list">
          <li
            class="qm-side-item"
            :class="{ active: scope === 'overview' && !hasActiveFacet }"
            @click="books.setScope('overview')"
          >
            <span>馆藏概览</span>
          </li>
          <li
            class="qm-side-item"
            :class="{ active: scope === 'reading' }"
            @click="books.setScope('reading')"
          >
            <span>最近在读</span>
            <span class="qm-side-count">{{ facets.reading_count }}</span>
          </li>
          <li
            class="qm-side-item"
            :class="{ active: scope === 'unfiled' }"
            @click="books.setScope('unfiled')"
          >
            <span>未归入专题</span>
            <span class="qm-side-count">{{ facets.unfiled_count }}</span>
          </li>
          <li
            class="qm-side-item"
            :class="{ active: scope === 'download' }"
            @click="books.setScope('download')"
          >
            <span>含下载地址</span>
            <span class="qm-side-count">{{ facets.download_count }}</span>
          </li>
          <li
            class="qm-side-item"
            :class="{ active: scope === 'all' }"
            @click="books.setScope('all')"
          >
            <span>全部馆藏书目</span>
            <span class="qm-side-count">{{ facets.total_books }}</span>
          </li>
          <li
            class="qm-side-item"
            :class="{ active: scope === 'trash' }"
            @click="books.setScope('trash')"
          >
            <span>回收站</span>
            <span class="qm-side-count">{{ facets.deleted_count }}</span>
          </li>
        </ul>
      </div>

      <div class="qm-side-block">
        <div class="qm-side-head qm-side-head-row">
          <span>专题书架</span>
          <button type="button" class="qm-side-add" title="新建专题书架" @click="openCreateShelfDialog">＋</button>
        </div>
        <div v-if="!shelfTree.length" class="qm-side-empty">
          暂无专题，点击右上「＋」创建
        </div>
        <ul v-else class="qm-side-list">
          <li
            v-for="sh in shelfTree"
            :key="sh.id"
            class="qm-side-item"
            :class="{ active: scope === `shelf:${sh.id}` }"
            :style="{ paddingLeft: `${8 + sh.level * 14}px` }"
            @click="books.setScope(`shelf:${sh.id}`)"
          >
            <span class="qm-side-name">{{ sh.name }}</span>
            <span class="qm-side-tail">
              <span class="qm-side-count">{{ sh.book_count }} 本 · {{ sh.work_count ?? 0 }} 篇</span>
              <button
                type="button"
                class="qm-side-edit"
                title="编辑专题"
                @click.stop="openEditShelfDialog(sh)"
              >✎</button>
            </span>
          </li>
        </ul>
      </div>

      <div class="qm-side-block">
        <div class="qm-side-head">阅读状态</div>
        <div class="qm-facet-chips">
          <button
            v-for="opt in STATUS_SEG_OPTIONS"
            :key="opt.value"
            type="button"
            class="qm-facet-chip"
            :class="{ active: filters.readingStatus === opt.value }"
            @click="toggleReadingStatusFilter(opt.value)"
          >
            {{ opt.label }}
          </button>
        </div>
      </div>

      <div v-if="facets.authors.length || facets.tags.length" class="qm-side-block qm-side-selects">
        <QmSelect
          v-if="facets.authors.length"
          v-model="filters.authorId"
          :options="authorFilterOptions"
          searchable
          aria-label="按作者筛选"
          @update:model-value="books.loadList({ targetPage: 1 })"
        />
        <QmSelect
          v-if="facets.tags.length"
          v-model="filters.tagId"
          :options="tagFilterOptions"
          searchable
          aria-label="按标签筛选"
          @update:model-value="books.loadList({ targetPage: 1 })"
        />
      </div>
    </aside>

    <section class="qm-books-main">
      <header class="qm-books-toolbar">
        <div class="qm-books-tb-left">
          <QmButton
            icon-only
            size="sm"
            :aria-label="sidebarOpen ? '收起馆藏栏' : '展开馆藏栏'"
            :title="sidebarOpen ? '收起馆藏栏' : '展开馆藏栏'"
            @click="sidebarOpen = !sidebarOpen"
          >
            <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
              <path d="M6 2.8v10.4" />
            </svg>
          </QmButton>

          <input
            v-model="keywordInput"
            type="search"
            class="qm-input qm-books-search"
            placeholder="搜索书名、作者、丛书、ISBN…"
            aria-label="搜索书库"
          />
        </div>

        <div class="qm-books-tb-right">
          <QmButton @click="books.navigate('works')">{{ currentShelf ? '专题作品' : '作品' }}</QmButton>
          <QmButton @click="books.navigate('authors')">作者</QmButton>
          <div v-if="!isOverview" class="qm-seg" role="tablist" aria-label="视图模式">
            <button
              type="button"
              class="qm-seg-item"
              :class="{ active: viewMode === 'table' }"
              @click="viewMode = 'table'"
            >表格盘点</button>
            <button
              type="button"
              class="qm-seg-item"
              :class="{ active: viewMode === 'grid' }"
              @click="viewMode = 'grid'"
            >书架网格</button>
          </div>
          <QmButton variant="primary" size="sm" @click="openCreateBookDialog">＋ 录入新书</QmButton>
        </div>
      </header>

      <div v-if="selectedIds.length && !isOverview" class="qm-batch-bar">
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
          <QmButton variant="text" size="sm" @click="books.clearSelection">取消</QmButton>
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
              <button type="button" class="qm-link-btn" @click="books.setScope('reading')">查看全部 →</button>
            </div>
            <div v-if="!readingHighlights.length" class="qm-overview-empty">
              暂无「在读」书目，可点击右上角「录入新书」开始记录。
            </div>
            <div v-else class="qm-reading-strip">
              <article
                v-for="b in readingHighlights"
                :key="b.id"
                class="qm-reading-mini"
                @click="books.openDrawer(b.id)"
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
                @click="books.setScope(`shelf:${sh.id}`)"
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
          <div v-else-if="!items.length" class="qm-stage-empty">
            <p>当前条件下暂无书目</p>
            <QmButton v-if="hasActiveFacet" variant="secondary" size="sm" @click="books.resetFilters">
              清空筛选条件
            </QmButton>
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
                      书名 / 丛书
                      <span v-if="filters.sortBy === 'title_sort'">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                    </th>
                    <th class="qm-sortable" @click="toggleSort('author_sort')">
                      署名（著/编/校/注/译）
                      <span v-if="filters.sortBy === 'author_sort'">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                    </th>
                    <th>所属专题</th>
                    <th>标签</th>
                    <th>状态</th>
                    <th class="qm-sortable" @click="toggleSort('rating')">
                      评分
                      <span v-if="filters.sortBy === 'rating'">{{ filters.order === 'asc' ? '↑' : '↓' }}</span>
                    </th>
                    <th>载体/正文</th>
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
                      <button type="button" class="qm-table-title-btn" @click="books.openDrawer(b.id)">
                        {{ b.title }}
                      </button>
                      <div v-if="b.series" class="qm-table-series">
                        {{ b.series }}<template v-if="b.series_index !== null"> #{{ b.series_index }}</template>
                      </div>
                    </td>
                    <td class="qm-table-authors">
                      <template v-if="b.authors.length">
                        <span v-for="(a, idx) in b.authors" :key="`${a.id}-${a.role}`">
                          {{ idx > 0 ? '、' : '' }}{{ a.name }}<span class="qm-role-tag">[{{ ROLE_LABELS[a.role] }}]</span>
                        </span>
                      </template>
                      <span v-else class="qm-muted">—</span>
                    </td>
                    <td>
                      <div v-if="b.shelves.length" class="qm-table-shelves">
                        <span v-for="sh in b.shelves" :key="sh.id" class="qm-badge">{{ sh.name }}</span>
                      </div>
                      <span v-else class="qm-muted">未归档</span>
                    </td>
                    <td>
                      <div v-if="b.tags.length" class="qm-table-shelves">
                        <span v-for="tag in b.tags.slice(0, 3)" :key="tag.id" class="qm-badge"># {{ tag.name }}</span>
                      </div>
                      <span v-else class="qm-muted">—</span>
                    </td>
                    <td>
                      <span class="qm-badge qm-status-badge" :data-status="b.reading_status">
                        {{ STATUS_LABELS[b.reading_status] }}
                      </span>
                    </td>
                    <td>{{ b.rating ? '★'.repeat(b.rating) : '—' }}</td>
                    <td>
                      <span v-if="b.chapter_count" class="qm-badge">{{ b.chapter_count }} 章</span>
                      <span v-if="b.has_download" class="qm-badge" style="margin-left:4px;">含下载</span>
                      <span v-else-if="b.edition_count && !b.chapter_count" class="qm-badge">{{ b.edition_count }} 版</span>
                      <span v-if="!b.chapter_count && !b.has_download && !b.edition_count" class="qm-muted">—</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div v-else class="qm-books-grid">
              <article
                v-for="b in items"
                :key="b.id"
                class="qm-grid-card"
                :class="{ selected: selectedIds.includes(b.id) }"
                @click="books.openDrawer(b.id)"
              >
                <input
                  type="checkbox"
                  class="qm-grid-check"
                  :checked="selectedIds.includes(b.id)"
                  aria-label="选择书籍"
                  @click.stop
                  @change="books.toggleSelect(b.id)"
                />
                <div class="qm-cover-md">
                  <img v-if="b.cover_url" :src="b.cover_url" :alt="b.title" loading="lazy" />
                  <span v-else>{{ b.title.slice(0, 8) }}</span>
                </div>
                <div class="qm-grid-title">{{ b.title }}</div>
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
    </section>

    <!-- 右侧按需详情抽屉 -->
    <Teleport to="body">
      <div v-if="drawerOpen" class="qm-drawer-scrim" @mousedown.self="books.closeDrawer()">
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
                  <button
                    v-for="star in [1, 2, 3, 4, 5]"
                    :key="star"
                    type="button"
                    class="qm-star-btn"
                    :class="{ active: (current.rating ?? 0) >= star }"
                    :title="current.rating === star ? '再次点击取消评分' : `${star} 星`"
                    @click="handleRatingClick(star)"
                  >★</button>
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
                        <QmButton variant="text" size="sm" @click="handleDeleteEdition(ed)">删除</QmButton>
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
      @close="bookDialogOpen = false"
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
.catalog-pane {
  flex: 1;
  min-width: 0;
  height: 100%;
  overflow: auto;
  background: var(--bg);
  color: var(--text);
}
.catalog-content {
  max-width: 960px;
  margin: auto;
  padding: 20px clamp(12px, 4vw, 40px);
  font-size: 14px;
  overflow-wrap: anywhere;
}
.catalog-content :deep(.catalog-form) {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  max-width: 760px;
  margin: 16px auto;
  gap: 14px;
}
.catalog-content :deep(.catalog-line) {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-block: 8px;
}
.catalog-content :deep(.catalog-line > input) { flex: 1 1 145px; min-width: 0; }
.catalog-content :deep(label) { display: grid; gap: 6px; }
.catalog-content :deep(textarea.qm-input) { height: auto; line-height: 1.7; resize: vertical; }
.catalog-content :deep(.catalog-row) {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  text-align: left;
  color: var(--text);
  padding: 12px 8px;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
}
.catalog-content :deep(.work-row .catalog-row) { flex: 1; min-width: 0; }
.catalog-content :deep(.catalog-row span) { color: var(--text-2); font-size: 13px; }
.catalog-content :deep(.catalog-row:hover) { background: var(--accent-soft); }
.catalog-content :deep([role="alert"]) { color: var(--danger, var(--text)); }
.catalog-content :deep(.qm-pager) { margin: 16px auto; }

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
  padding: 2px 4px;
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

.qm-side-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 5px 8px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 13px;
  color: var(--text);
}

.qm-side-item:hover {
  background: var(--line);
}

.qm-side-item.active {
  background: var(--accent-soft);
  color: var(--accent);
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
  gap: 4px;
  flex-shrink: 0;
}

.qm-side-count {
  font-size: 11.5px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}

.qm-side-item.active .qm-side-count {
  color: var(--accent);
}

.qm-side-edit {
  display: none;
  border: 0;
  background: transparent;
  color: var(--text-2);
  cursor: pointer;
  font-size: 12px;
  padding: 0 2px;
}

.qm-side-item:hover .qm-side-edit {
  display: inline;
}

.qm-facet-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  padding: 2px 6px;
}

.qm-facet-chip {
  font-size: 11.5px;
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  color: var(--text-2);
  cursor: pointer;
}

.qm-facet-chip.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

.qm-side-selects {
  gap: 8px;
  padding: 0 4px;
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
  padding: 8px 18px;
  background: var(--accent-soft);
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
  max-width: 980px;
  margin: 0 auto;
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

/* 右侧详情抽屉 */
.qm-drawer-scrim {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.28);
  z-index: 95;
  display: flex;
  justify-content: flex-end;
}

.qm-book-drawer {
  width: min(580px, 100vw);
  height: 100%;
  background: var(--surface);
  border-left: 1px solid var(--line);
  box-shadow: var(--float-shadow);
  display: flex;
  flex-direction: column;
}

.qm-drawer-head {
  padding: 12px 18px;
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.qm-drawer-head-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-drawer-head-ops {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.qm-drawer-body {
  flex: 1;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 18px 20px 40px;
  display: flex;
  flex-direction: column;
  gap: 18px;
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

@media (max-width: 768px) {
  .qm-books-sidebar {
    position: fixed;
    top: 48px;
    bottom: 0;
    left: 0;
    z-index: 60;
    box-shadow: var(--float-shadow);
  }

  .qm-books-search {
    width: 100%;
  }

  .qm-books-scroll {
    padding: 14px 12px 32px;
  }
}
</style>
