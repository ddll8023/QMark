/** 书库导航及书目状态：管理目录切换、详情定位、阅读位置、专题与书目筛选；作品与人物检索由各自组合函数维护。 */
import { computed, reactive, ref } from 'vue'
import {
  fetchBookDetail,
  fetchBookFacets,
  fetchBooks,
  type BookDetail,
  type BookFacets,
  type BookShelf,
  type BookSortBy,
  type BookSummary,
  type EditionFormat,
  type ReadingStatus,
  type SortOrder,
} from '../api/books'
import { isAppError, messageOf } from '../api/client'

export type BookScope = 'overview' | 'all' | 'reading' | 'unfiled' | 'download' | 'trash' | `shelf:${number}`
export type BookViewMode = 'table' | 'grid'

export interface BookFilters {
  readingStatus: ReadingStatus | null
  tagId: number | null
  authorId: number | null
  format: EditionFormat | null
  minRating: number | null
  keyword: string
  sortBy: BookSortBy
  order: SortOrder
}

export interface ShelfTreeNode extends BookShelf {
  level: number
}

const DEFAULT_PAGE_SIZE = 50

function parseScopeFromUrl(): BookScope {
  const raw = new URLSearchParams(window.location.search).get('scope')
  if (!raw) return 'overview'
  if (raw === 'overview' || raw === 'all' || raw === 'reading' || raw === 'unfiled' || raw === 'download' || raw === 'trash') {
    return raw
  }
  if (/^shelf:\d+$/.test(raw)) return raw as BookScope
  return 'overview'
}

function parseBookIdFromUrl(): number | null {
  const raw = new URLSearchParams(window.location.search).get('book')
  if (!raw) return null
  const id = Number(raw)
  return Number.isInteger(id) && id > 0 ? id : null
}

export type Catalog = 'books' | 'works' | 'authors'

/** 解析目录和详情编号，未指定目录时默认展示书籍。 */
function readCatalog() {
  const params = new URLSearchParams(window.location.search)
  const value = params.get('catalog')
  const catalog: Catalog = value === 'works' || value === 'authors' ? value : 'books'
  const id = Number(params.get('entry'))
  return { catalog, entry: Number.isSafeInteger(id) && id > 0 ? id : null }
}

/** 写入书库导航位置，不持久化列表筛选或编辑草稿。 */
function writeScopeToUrl(nextScope: BookScope, readingBookId: number | null = null,
                         catalog: Catalog = 'books', entry: number | null = null): void {
  const params = new URLSearchParams(window.location.search)
  params.set('module', 'books')
  if (catalog === 'books') params.delete('catalog')
  else params.set('catalog', catalog)
  if (entry) params.set('entry', String(entry))
  else params.delete('entry')
  if (nextScope === 'overview') params.delete('scope')
  else params.set('scope', nextScope)
  if (readingBookId) params.set('book', String(readingBookId))
  else params.delete('book')
  const query = params.toString()
  window.history.pushState({}, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`)
}

export function useBooks() {
  const scope = ref<BookScope>(parseScopeFromUrl())
  // 窄屏（< 768px）默认用封面网格：表格四列会把书名列压成多行。
  const narrowScreen = window.matchMedia('(max-width: 767px)').matches
  const viewMode = ref<BookViewMode>(narrowScreen ? 'grid' : 'table')
  const readingBookId = ref<number | null>(parseBookIdFromUrl())
  const catalog = ref<Catalog>(readCatalog().catalog)
  const entry = ref<number | null>(readCatalog().entry)

  /** 切换书库内部目录；书籍目标带编号时打开详情抽屉，而非阅读器。 */
  function navigate(target: Catalog, id: number | null = null): void {
    closeDrawer(false)
    catalog.value = target
    entry.value = id
    readingBookId.value = null
    writeScopeToUrl(scope.value, null, target, id)
    if (target === 'books') {
      void loadList()
      if (id) void openDrawer(id)
    }
  }

  /** 按浏览器历史恢复目录和定位，不把恢复动作重新写入历史。 */
  const onPopState = () => {
    const next = parseScopeFromUrl()
    const nextBookId = parseBookIdFromUrl()
    readingBookId.value = nextBookId
    const state = readCatalog()
    catalog.value = state.catalog
    entry.value = state.entry
    closeDrawer(false)
    if (state.catalog === 'books' && state.entry && !nextBookId) void openDrawer(state.entry)
    if (next !== scope.value) {
      scope.value = next
      selectedIds.value = []
      if (next === 'overview') clearFacetsOnly()
      page.value = 1
      void loadList()
    }
  }
  window.addEventListener('popstate', onPopState)

  const filters = reactive<BookFilters>({
    readingStatus: null,
    tagId: null,
    authorId: null,
    format: null,
    minRating: null,
    keyword: '',
    sortBy: 'updated_at',
    order: 'desc',
  })

  const items = ref<BookSummary[]>([])
  const readingHighlights = ref<BookSummary[]>([])
  /** 概览专题卡书名预览：专题 id → 首页书名（、连接），加载失败留空由模板回退。 */
  const shelfPreviews = ref<Record<number, string>>({})
  const total = ref(0)
  const page = ref(1)
  const pageSize = ref(DEFAULT_PAGE_SIZE)

  const facets = ref<BookFacets>({
    shelves: [],
    authors: [],
    tags: [],
    statuses: [],
    total_books: 0,
    reading_count: 0,
    unfiled_count: 0,
    download_count: 0,
    deleted_count: 0,
  })

  const selectedIds = ref<number[]>([])
  const drawerOpen = ref(false)
  const activeId = ref<number | null>(null)
  const current = ref<BookDetail | null>(null)

  const listLoading = ref(false)
  const detailLoading = ref(false)
  const listError = ref<string | null>(null)
  const detailError = ref<string | null>(null)

  let listController: AbortController | null = null
  let detailController: AbortController | null = null
  let listSeq = 0
  let detailSeq = 0

  const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))

  const hasActiveFacet = computed(() => {
    return Boolean(
      filters.readingStatus !== null ||
        filters.tagId !== null ||
        filters.authorId !== null ||
        (filters.format !== null && filters.format !== '') ||
        filters.minRating !== null ||
        filters.keyword.trim(),
    )
  })

  /** 处于概览首页：scope 为 overview 且未附加任何分面或关键词过滤。 */
  const isOverview = computed(() => scope.value === 'overview' && !hasActiveFacet.value)

  /** 把扁平专题按层级深度展平，供侧栏缩进与选择框复用。 */
  const shelfTree = computed<ShelfTreeNode[]>(() => {
    const byParent = new Map<number | null, BookShelf[]>()
    for (const s of facets.value.shelves ?? []) {
      const list = byParent.get(s.parent_id) ?? []
      list.push(s)
      byParent.set(s.parent_id, list)
    }
    const result: ShelfTreeNode[] = []
    const walk = (parentId: number | null, level: number, visited: Set<number>) => {
      const children = byParent.get(parentId) ?? []
      for (const child of children) {
        if (visited.has(child.id)) continue
        visited.add(child.id)
        result.push({ ...child, level })
        walk(child.id, level + 1, visited)
      }
    }
    walk(null, 0, new Set())
    return result
  })

  const currentShelf = computed<BookShelf | null>(() => {
    if (!scope.value.startsWith('shelf:')) return null
    const id = Number(scope.value.slice(6))
    return facets.value.shelves.find((s) => s.id === id) ?? null
  })

  async function loadFacets(): Promise<void> {
    try {
      const data = await fetchBookFacets()
      facets.value = {
        shelves: Array.isArray(data?.shelves) ? data.shelves : [],
        authors: Array.isArray(data?.authors) ? data.authors : [],
        tags: Array.isArray(data?.tags) ? data.tags : [],
        statuses: Array.isArray(data?.statuses) ? data.statuses : [],
        total_books: data?.total_books ?? 0,
        reading_count: data?.reading_count ?? 0,
        unfiled_count: data?.unfiled_count ?? 0,
        download_count: data?.download_count ?? 0,
        deleted_count: data?.deleted_count ?? 0,
      }
      // facets 是预览目标的来源：若概览加载先于 facets 完成，在此补拉一次避免漏填
      if (isOverview.value) void loadOverviewShelfPreviews()
    } catch {
      // 统计刷新失败不阻断当前页面
    }
  }

  async function loadOverviewHighlights(): Promise<void> {
    try {
      const res = await fetchBooks({
        readingStatus: 'reading',
        sortBy: 'updated_at',
        order: 'desc',
        page: 1,
        pageSize: 6,
      })
      readingHighlights.value = res.items
    } catch {
      readingHighlights.value = []
    }
  }

  /** 概览专题卡的书名预览：按概览展示的专题（level<=1）各取首页书名，走既有列表接口的 shelfId（含子专题）口径，与卡片计数同源；失败静默留空，不阻断概览。 */
  async function loadOverviewShelfPreviews(): Promise<void> {
    const targets = shelfTree.value.filter((s) => s.level <= 1)
    if (!targets.length) {
      shelfPreviews.value = {}
      return
    }
    const entries = await Promise.all(
      targets.map(async (s) => {
        try {
          const res = await fetchBooks({ shelfId: s.id, page: 1, pageSize: 4 })
          return [s.id, res.items.map((b) => b.title).join('、')] as const
        } catch {
          return [s.id, ''] as const
        }
      }),
    )
    const next: Record<number, string> = {}
    for (const [id, titles] of entries) next[id] = titles
    shelfPreviews.value = next
  }

  async function openDrawer(id: number): Promise<void> {
    if (current.value?.id !== id) current.value = null
    activeId.value = id
    drawerOpen.value = true
    detailError.value = null
    detailController?.abort()

    const seq = ++detailSeq
    detailController = new AbortController()
    detailLoading.value = true
    try {
      const detail = await fetchBookDetail(id, detailController.signal)
      if (seq !== detailSeq) return
      current.value = detail
    } catch (error) {
      if (seq !== detailSeq) return
      if (isAppError(error) && error.kind === 'cancelled') return
      detailError.value = messageOf(error, '加载书籍详情失败')
    } finally {
      if (seq === detailSeq) detailLoading.value = false
    }
  }

  function closeDrawer(sync = true): void {
    if (sync && catalog.value === 'books' && entry.value) {
      entry.value = null
      writeScopeToUrl(scope.value)
    }
    drawerOpen.value = false
    detailController?.abort()
  }

  async function loadList(options: { targetPage?: number } = {}): Promise<void> {
    if (options.targetPage !== undefined) {
      page.value = Math.max(1, options.targetPage)
    }

    if (isOverview.value) {
      selectedIds.value = []
      await Promise.all([loadOverviewHighlights(), loadOverviewShelfPreviews()])
      return
    }

    const seq = ++listSeq
    listController?.abort()
    listController = new AbortController()
    listLoading.value = true
    listError.value = null

    const shelfId = scope.value.startsWith('shelf:') ? Number(scope.value.slice(6)) : null
    const unfiledOnly = scope.value === 'unfiled'
    const hasDownload = scope.value === 'download'
    const deleted = scope.value === 'trash'
    const readingStatus = scope.value === 'reading' ? 'reading' : filters.readingStatus

    try {
      const result = await fetchBooks(
        {
          shelfId,
          unfiledOnly,
          hasDownload,
          readingStatus,
          tagId: filters.tagId,
          authorId: filters.authorId,
          format: filters.format,
          minRating: filters.minRating,
          keyword: filters.keyword,
          deleted,
          sortBy: filters.sortBy,
          order: filters.order,
          page: page.value,
          pageSize: pageSize.value,
        },
        listController.signal,
      )
      if (seq !== listSeq) return

      const maxPage = Math.max(1, Math.ceil(result.total / pageSize.value))
      if (page.value > maxPage && result.total > 0) {
        page.value = maxPage
        void loadList()
        return
      }

      items.value = result.items
      total.value = result.total
      selectedIds.value = selectedIds.value.filter((id) => result.items.some((b) => b.id === id))
    } catch (error) {
      if (seq !== listSeq) return
      if (isAppError(error) && error.kind === 'cancelled') return
      listError.value = messageOf(error, '加载书库列表失败')
    } finally {
      if (seq === listSeq) listLoading.value = false
    }
  }

  function openReader(bookId: number): void {
    readingBookId.value = bookId
    entry.value = null
    drawerOpen.value = false
    writeScopeToUrl(scope.value, bookId)
  }

  function setScope(nextScope: BookScope): void {
    catalog.value = 'books'
    entry.value = null
    closeDrawer(false)
    scope.value = nextScope
    readingBookId.value = null
    selectedIds.value = []
    if (nextScope === 'overview') {
      clearFacetsOnly()
    }
    page.value = 1
    writeScopeToUrl(nextScope, null)
    void loadList()
  }

  function clearFacetsOnly(): void {
    filters.readingStatus = null
    filters.tagId = null
    filters.authorId = null
    filters.format = null
    filters.minRating = null
    filters.keyword = ''
  }

  function resetFilters(): void {
    clearFacetsOnly()
    page.value = 1
    void loadList()
  }

  function setPage(nextPage: number): void {
    const clamped = Math.max(1, Math.min(totalPages.value, nextPage))
    if (clamped === page.value) return
    page.value = clamped
    void loadList()
  }

  function toggleSelect(id: number): void {
    if (selectedIds.value.includes(id)) {
      selectedIds.value = selectedIds.value.filter((x) => x !== id)
    } else {
      selectedIds.value = [...selectedIds.value, id]
    }
  }

  function toggleSelectAll(checked: boolean): void {
    selectedIds.value = checked ? items.value.map((b) => b.id) : []
  }

  function clearSelection(): void {
    selectedIds.value = []
  }

  function dispose(): void {
    window.removeEventListener('popstate', onPopState)
    listController?.abort()
    detailController?.abort()
  }

  return {
    scope,
    catalog,
    entry,
    navigate,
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
    activeId,
    current,
    listLoading,
    detailLoading,
    listError,
    detailError,
    loadFacets,
    loadList,
    setScope,
    resetFilters,
    setPage,
    openDrawer,
    closeDrawer,
    openReader,
    toggleSelect,
    toggleSelectAll,
    clearSelection,
    dispose,
  }
}
