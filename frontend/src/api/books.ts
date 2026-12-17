/** 书目、专题、署名、载体、目录与导入接口；作品及人物管理分别见 works.ts 和 authors.ts。 */
import { post } from './client'

export type ReadingStatus = 'want_to_read' | 'reading' | 'read' | 'on_hold'
export type EditionFormat = 'paper' | 'epub' | 'pdf' | 'audio' | 'other' | ''
export type AuthorRole = 'author' | 'editor' | 'collator' | 'annotator' | 'translator'
export type BookSortBy = 'updated_at' | 'created_at' | 'title_sort' | 'author_sort' | 'rating'
export type SortOrder = 'asc' | 'desc'
export type BatchAction =
  | 'set_status'
  | 'add_shelves'
  | 'remove_shelves'
  | 'add_tags'
  | 'delete'
  | 'restore'
  | 'purge'

export interface BookAuthor {
  id: number
  name: string
  role: AuthorRole
  sequence: number
}

export interface BookAuthorInput {
  id?: number
  name: string
  role: AuthorRole
}

export interface BookTag {
  id: number
  name: string
}

export interface BookShelf {
  work_count?: number
  id: number
  parent_id: number | null
  name: string
  description: string
  sort_order: number
  book_count: number
}

export interface BookEdition {
  id: number
  book_id: number
  edition_statement: string
  isbn13: string
  isbn10: string
  publisher: string
  pub_date: string
  page_count: number | null
  format: EditionFormat
  download_url: string
  download_note: string
  /** 第三方在线阅读网址（如识典古籍），与文件下载地址分列。 */
  read_url: string
  created_at: string
  updated_at: string
}

export interface BookEditionInput {
  edition_statement?: string
  isbn13?: string
  isbn10?: string
  publisher?: string
  pub_date?: string
  page_count?: number | null
  format?: EditionFormat
  download_url?: string
  download_note?: string
  read_url?: string
}

export interface BookSummary {
  id: number
  title: string
  subtitle: string
  cover_url: string
  reading_status: ReadingStatus
  rating: number | null
  series: string
  series_index: number | null
  authors: BookAuthor[]
  tags: BookTag[]
  shelves: BookShelf[]
  edition_count: number
  has_download: boolean
  chapter_count: number
  total_words: number
  deleted_at: string | null
  created_at: string
  updated_at: string
}

export interface BookChapterSummary {
  text_id?: number | null
  id: number
  book_id: number
  title: string
  word_count: number
  sort_order: number
  updated_at: string
  /** 非空表示该普通章在本书章节回收站中。 */
  deleted_at?: string | null
}

export interface BookChapterHeading {
  anchor: string
  level: number
  title: string
}

export interface BookChapterDetail extends BookChapterSummary {
  content: string
  created_at: string
  headings: BookChapterHeading[]
}

/** 章节作品软链接：anchor 为空即章级；valid 表示作品与小节当前均可用。 */
export interface BookChapterLink {
  id: number
  chapter_id: number
  anchor: string | null
  title: string
  work_id: number
  work_title: string | null
  valid: boolean
  work_deleted: boolean
  section_missing: boolean
}

export interface BookDetail extends BookSummary {
  original_title: string
  language: string
  description: string
  started_at: string | null
  finished_at: string | null
  /** 外部在线阅读的上次位置：章节链接与可读位置标签。 */
  last_read_url: string
  last_read_label: string
  chapters: BookChapterSummary[]
  editions: BookEdition[]
}

export interface BookPage {
  items: BookSummary[]
  total: number
  page: number
  page_size: number
}

export interface FacetItem {
  id: number
  name: string
  book_count: number
}

export interface NamedCount {
  value: string
  book_count: number
}

export interface BookFacets {
  shelves: BookShelf[]
  authors: FacetItem[]
  tags: FacetItem[]
  statuses: NamedCount[]
  total_books: number
  reading_count: number
  unfiled_count: number
  download_count: number
  deleted_count: number
}

export interface BookListQuery {
  shelfId?: number | null
  unfiledOnly?: boolean
  hasDownload?: boolean
  readingStatus?: ReadingStatus | null
  tagId?: number | null
  authorId?: number | null
  format?: EditionFormat | null
  minRating?: number | null
  keyword?: string
  deleted?: boolean
  sortBy?: BookSortBy
  order?: SortOrder
  page?: number
  pageSize?: number
}

export interface BookCreatePayload {
  title: string
  subtitle?: string
  original_title?: string
  language?: string
  description?: string
  series?: string
  series_index?: number | null
  cover_url?: string
  reading_status?: ReadingStatus
  rating?: number | null
  started_at?: string | null
  finished_at?: string | null
  authors?: BookAuthorInput[]
  tags?: string[]
  shelf_ids?: number[]
  edition?: BookEditionInput | null
}

export interface BookUpdatePayload extends Omit<BookCreatePayload, 'title' | 'edition'> {
  id: number
  title?: string
  clear_series_index?: boolean
  clear_rating?: boolean
  clear_started_at?: boolean
  clear_finished_at?: boolean
  last_read_url?: string | null
  last_read_label?: string | null
}

export interface BookImportItem {
  title: string
  subtitle?: string
  original_title?: string
  language?: string
  description?: string
  series?: string
  series_index?: number | null
  cover_url?: string
  reading_status?: ReadingStatus
  rating?: number | null
  started_at?: string | null
  finished_at?: string | null
  authors?: (BookAuthorInput | string)[]
  tags?: string[]
  shelf_ids?: number[]
  editions?: BookEditionInput[]
}

export interface BookImportResult {
  imported: { id: number; title: string }[]
  skipped: { title: string; reason: string }[]
  failed: { title: string; reason: string }[]
}

/** 分页查询书目列表。 */
export function fetchBooks(query: BookListQuery = {}, signal?: AbortSignal): Promise<BookPage> {
  return post<BookPage>(
    '/books/list',
    {
      shelf_id: query.shelfId ?? null,
      unfiled_only: query.unfiledOnly ?? false,
      has_download: query.hasDownload ?? false,
      reading_status: query.readingStatus ?? null,
      tag_id: query.tagId ?? null,
      author_id: query.authorId ?? null,
      format: query.format ?? null,
      min_rating: query.minRating ?? null,
      keyword: query.keyword ?? '',
      deleted: query.deleted ?? false,
      sort_by: query.sortBy ?? 'updated_at',
      order: query.order ?? 'desc',
      page: query.page ?? 1,
      page_size: query.pageSize ?? 50,
    },
    { signal },
  )
}

/** 读取单本书目完整详情。 */
export function fetchBookDetail(id: number, signal?: AbortSignal): Promise<BookDetail> {
  return post<BookDetail>('/books/detail', { id }, { signal })
}

/** 读取馆藏统计、专题书架树与分面候选。 */
export function fetchBookFacets(signal?: AbortSignal): Promise<BookFacets> {
  return post<BookFacets>('/books/facets', {}, { signal })
}

/** 新建书目。 */
export function createBook(payload: BookCreatePayload): Promise<BookDetail> {
  return post<BookDetail>('/books/create', payload)
}

/** 更新书目。 */
export function updateBook(payload: BookUpdatePayload): Promise<BookDetail> {
  return post<BookDetail>('/books/update', payload)
}

/** 快速更新阅读状态或评分。 */
export function updateBookStatus(payload: {
  id: number
  reading_status?: ReadingStatus
  rating?: number | null
  clear_rating?: boolean
}): Promise<BookDetail> {
  return post<BookDetail>('/books/status', payload)
}

/** 批量操作书目。 */
export function batchBooks(payload: {
  book_ids: number[]
  action: BatchAction
  reading_status?: ReadingStatus
  shelf_ids?: number[]
  tags?: string[]
}): Promise<{ affected: number }> {
  return post<{ affected: number }>('/books/batch', payload)
}

/** 批量导入 JSON 书目。 */
export function importBooks(items: BookImportItem[], skipExisting = true): Promise<BookImportResult> {
  return post<BookImportResult>('/books/import', { items, skip_existing: skipExisting })
}

/** 软删除书籍进入书库回收站。 */
export function deleteBook(id: number): Promise<void> {
  return post<void>('/books/delete', { id })
}

/** 从书库回收站恢复书籍。 */
export function restoreBook(id: number): Promise<BookDetail> {
  return post<BookDetail>('/books/restore', { id })
}

/** 彻底物理删除书籍。 */
export function purgeBook(id: number): Promise<void> {
  return post<void>('/books/purge', { id })
}

/** 新建专题书架。 */
export function createBookShelf(payload: {
  name: string
  parent_id?: number | null
  description?: string
  sort_order?: number
}): Promise<BookShelf> {
  return post<BookShelf>('/books/shelf/create', payload)
}

/** 更新专题书架。 */
export function updateBookShelf(payload: {
  id: number
  name?: string
  parent_id?: number | null
  clear_parent?: boolean
  description?: string
  sort_order?: number
}): Promise<BookShelf> {
  return post<BookShelf>('/books/shelf/update', payload)
}

/** 删除专题书架（子级上提，不删除书籍）。 */
export function deleteBookShelf(id: number): Promise<void> {
  return post<void>('/books/shelf/delete', { id })
}

/** 新增载体版本或文件下载地址。 */
export function createBookEdition(bookId: number, payload: BookEditionInput): Promise<BookEdition> {
  return post<BookEdition>('/books/edition/create', { book_id: bookId, ...payload })
}

/** 更新载体版本。 */
export function updateBookEdition(
  id: number,
  payload: BookEditionInput & { clear_page_count?: boolean },
): Promise<BookEdition> {
  return post<BookEdition>('/books/edition/update', { id, ...payload })
}

/** 删除载体版本。 */
export function deleteBookEdition(id: number): Promise<void> {
  return post<void>('/books/edition/delete', { id })
}

/** 读取书籍章节目录（不含正文）。 */
export function fetchBookChapters(bookId: number, signal?: AbortSignal): Promise<BookChapterSummary[]> {
  return post<BookChapterSummary[]>('/books/chapter/list', { id: bookId }, { signal })
}

/** 按目录项读取普通章或被引用版本的正文与字数。 */
export function fetchBookChapterDetail(id: number, signal?: AbortSignal): Promise<BookChapterDetail> {
  return post<BookChapterDetail>('/books/chapter/detail', { id }, { signal })
}

/** 创建普通章节，或以 text_id 收录作品文本而不复制正文。 */
export function createBookChapter(payload: {
  text_id?: number
  book_id: number
  title: string
  content?: string
  sort_order?: number
}): Promise<BookChapterDetail> {
  return post<BookChapterDetail>('/books/chapter/create', payload)
}

/** 更新标题或排序；引用项必须省略 content。 */
export function updateBookChapter(payload: {
  id: number
  title?: string
  content?: string
  sort_order?: number
}): Promise<BookChapterDetail> {
  return post<BookChapterDetail>('/books/chapter/update', payload)
}

/** 删除普通章节（移入章节回收站）或解除收录，保留作品及文本版本。 */
export function deleteBookChapter(id: number): Promise<void> {
  return post<void>('/books/chapter/delete', { id })
}

/** 批量删除目录项：普通章移入章节回收站，收录项解除收录。 */
export function deleteBookChapters(
  bookId: number,
  ids: number[],
): Promise<{ deleted: number; unlinked: number }> {
  return post<{ deleted: number; unlinked: number }>('/books/chapter/delete-batch', {
    book_id: bookId,
    ids,
  })
}

/** 读取本书章节回收站（仅已软删除的普通章）。 */
export function fetchDeletedBookChapters(
  bookId: number,
  signal?: AbortSignal,
): Promise<BookChapterSummary[]> {
  return post<BookChapterSummary[]>('/books/chapter/trash/list', { id: bookId }, { signal })
}

/** 恢复章节回收站所选章节。 */
export function restoreBookChapters(
  bookId: number,
  ids: number[],
): Promise<{ restored: number }> {
  return post<{ restored: number }>('/books/chapter/restore', { book_id: bookId, ids })
}

/** 彻底删除章节回收站所选章节及其软链接，不可恢复。 */
export function purgeBookChapters(
  bookId: number,
  ids: number[],
): Promise<{ purged: number }> {
  return post<{ purged: number }>('/books/chapter/purge', { book_id: bookId, ids })
}

/** 读取章节与章内各小节的软链接。 */
export function fetchChapterLinks(
  chapterId: number, signal?: AbortSignal,
): Promise<BookChapterLink[]> {
  return post<BookChapterLink[]>('/books/chapter/link/list', { id: chapterId }, { signal })
}

/** 在章节或指定小节处单向链接一部作品，不改变章节正文。 */
export function createChapterLink(payload: {
  chapter_id: number
  work_id: number
  anchor?: string | null
}): Promise<BookChapterLink> {
  return post<BookChapterLink>('/books/chapter/link/create', payload)
}

/** 移除一条章节作品软链接。 */
export function deleteChapterLink(id: number): Promise<void> {
  return post<void>('/books/chapter/link/delete', { id })
}

/** 拆章导入只创建普通章；覆盖时替换整份目录，解除已有收录。 */
export function importBookChapters(payload: {
  book_id: number
  chapters: { title: string; content: string }[]
  replace_existing?: boolean
}): Promise<BookChapterSummary[]> {
  return post<BookChapterSummary[]>('/books/chapter/import', payload)
}
