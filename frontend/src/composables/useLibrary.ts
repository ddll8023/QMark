/** 知识库视图状态：分类与文档加载、正文草稿与导入；文档请求持有序号以隔离竞态。 */
import { computed, ref } from 'vue'
import type { Ref } from 'vue'
import { isAppError, messageOf } from '../api/client'
import type { DocumentUpdatePayload } from '../api/workspace'
import * as api from '../api/workspace'
import type {
  Category,
  DocumentDetail,
  DocumentSummary,
  ImportIssue,
  ImportResult,
} from '../api/types'

/** 列表与详情共用的加载状态，供视图切换占位。 */
export type LoadStatus = 'idle' | 'loading' | 'success' | 'empty' | 'error'

/** 文档属性弹窗一次提交的字段。 */
export interface DocumentMetaInput {
  title: string
  categoryId: number | null
}

export function useLibrary() {
  const categories = ref<Category[]>([])
  const documents = ref<DocumentSummary[]>([])
  const currentCategoryId = ref<number | null>(null)
  /** 当前是否只看未分类：与 currentCategoryId 并存，避免用 null 兼职「全部」与「未分类」两种语义。 */
  const onlyUncategorized = ref(false)
  const currentDocument = ref<DocumentDetail | null>(null)
  const draft = ref('')
  const title = ref('')
  const activeAnchor = ref<string | null>(null)
  const status = ref<LoadStatus>('idle')
  const error = ref<string | null>(null)
  const saving = ref(false)
  // 导入与保存互斥展示：导入期间工具栏仍应显示保存状态，不能借用 saving。
  const importing = ref(false)

  let docToken = 0

  const dirty = computed<boolean>(() => {
    const doc = currentDocument.value
    if (!doc) return false
    return draft.value !== (doc.content || '') || title.value !== doc.title
  })

  function fail(exc: unknown, token: number, target?: Ref<LoadStatus>): void {
    if (token !== docToken || (isAppError(exc) && exc.kind === 'cancelled')) return
    error.value = isAppError(exc) ? exc.message : '加载失败'
    if (target) target.value = 'error'
  }

  async function loadCategories(): Promise<void> {
    try {
      categories.value = (await api.fetchCategories()) || []
    } catch (exc) {
      error.value = messageOf(exc, '分类加载失败')
    }
  }

  /** 新建分类；重名等业务错误写入共享 error，返回是否成功。 */
  async function createCategory(name: string): Promise<boolean> {
    const value = name.trim()
    if (!value) return false
    error.value = null
    try {
      await api.createCategory({ name: value })
      await loadCategories()
      return true
    } catch (exc) {
      error.value = messageOf(exc, '新建分类失败')
      return false
    }
  }

  /** 重命名分类，文档归类随 category_id 不变。 */
  async function renameCategory(id: number, name: string): Promise<boolean> {
    const value = name.trim()
    if (!value) return false
    error.value = null
    try {
      await api.updateCategory({ id, name: value })
      await loadCategories()
      return true
    } catch (exc) {
      error.value = messageOf(exc, '重命名失败')
      return false
    }
  }

  /** 删除分类；其下文档转未分类，若删除的是当前分类则退回全部文档视图。 */
  async function deleteCategory(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.deleteCategory(id)
      await loadCategories()
      if (currentCategoryId.value === id) {
        currentDocument.value = null
        draft.value = ''
        title.value = ''
        await loadDocuments(null)
        if (documents.value.length) await selectDocument(documents.value[0].id)
      }
      return true
    } catch (exc) {
      error.value = messageOf(exc, '删除分类失败')
      return false
    }
  }

  /** 修改文档标题与所属分类；不触碰草稿，成功后按当前分类重拉列表。 */
  async function updateDocumentMeta(
    id: number,
    { title: nextTitle, categoryId }: DocumentMetaInput,
  ): Promise<DocumentDetail | null> {
    error.value = null
    try {
      const payload: DocumentUpdatePayload = { id, title: nextTitle, category_id: categoryId }
      const data = await api.updateDocument(payload)
      const doc = currentDocument.value
      if (doc && doc.id === id) {
        currentDocument.value = {
          ...doc,
          title: data.title,
          category_id: data.category_id,
          updated_at: data.updated_at,
        }
      }
      await loadDocuments(currentCategoryId.value, onlyUncategorized.value)
      return data
    } catch (exc) {
      error.value = messageOf(exc, '保存失败')
      return null
    }
  }

  /** 软删除文档，移出列表；当前文档被删时清空编辑区。 */
  async function deleteDocument(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.deleteDocument(id)
      documents.value = documents.value.filter((item) => item.id !== id)
      if (currentDocument.value?.id === id) {
        currentDocument.value = null
        draft.value = ''
        title.value = ''
      }
      return true
    } catch (exc) {
      error.value = messageOf(exc, '删除失败')
      return false
    }
  }

  /** 撤销软删除；恢复后原分类已不存在时落为未分类，按当前分类重拉列表。 */
  async function restoreDocument(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.restoreDocument(id)
      await loadDocuments(currentCategoryId.value, onlyUncategorized.value)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '恢复失败')
      return false
    }
  }

  /** 拉取列表：categoryId 为 null 且 uncategorized 为真时只看未分类，否则 null 表示全部分类。 */
  async function loadDocuments(
    categoryId: number | null = null,
    uncategorized = false,
  ): Promise<void> {
    const token = ++docToken
    status.value = 'loading'
    error.value = null
    try {
      const data = await api.fetchDocuments({ categoryId, onlyUncategorized: uncategorized })
      if (token !== docToken) return
      documents.value = data || []
      currentCategoryId.value = categoryId
      onlyUncategorized.value = uncategorized
      status.value = documents.value.length ? 'success' : 'empty'
    } catch (exc) {
      fail(exc, token, status)
    }
  }

  async function selectDocument(id: number): Promise<void> {
    const token = ++docToken
    status.value = 'loading'
    error.value = null
    try {
      const data = await api.fetchDocument(id)
      if (token !== docToken) return
      currentDocument.value = data
      draft.value = data.content || ''
      title.value = data.title
      activeAnchor.value = null
      status.value = 'success'
    } catch (exc) {
      fail(exc, token, status)
    }
  }

  /** 更新大纲高亮对应的当前章节。 */
  function setActiveAnchor(anchor: string | null): void {
    activeAnchor.value = anchor
  }

  async function saveDocument(): Promise<boolean> {
    const doc = currentDocument.value
    if (!doc) return false
    saving.value = true
    error.value = null
    try {
      const data = await api.updateDocument({
        id: doc.id,
        title: title.value.trim() || doc.title,
        content: draft.value,
      })
      currentDocument.value = data
      draft.value = data.content || ''
      title.value = data.title
      documents.value = documents.value.map((item) =>
        item.id === data.id
          ? {
              ...item,
              title: data.title,
              excerpt: data.excerpt,
              word_count: data.word_count,
              section_count: data.headings.length,
              updated_at: data.updated_at,
            }
          : item
      )
      return true
    } catch (exc) {
      error.value = messageOf(exc, '保存失败')
      return false
    } finally {
      saving.value = false
    }
  }

  async function createNewDocument(): Promise<DocumentDetail | null> {
    saving.value = true
    error.value = null
    try {
      const data = await api.createDocument({
        category_id: currentCategoryId.value,
        title: '未命名文档',
        content: '',
      })
      await loadDocuments(currentCategoryId.value, onlyUncategorized.value)
      await selectDocument(data.id)
      return data
    } catch (exc) {
      error.value = messageOf(exc, '新建失败')
      return null
    } finally {
      saving.value = false
    }
  }

  /** 导入一批 .md：先在本地滤掉非 Markdown，再一次性提交并选中首篇导入的文档。 */
  async function importFiles(files: File[]): Promise<ImportResult | null> {
    const markdown: File[] = []
    const ignored: ImportIssue[] = []
    for (const file of files) {
      if (/\.md$/i.test(file.name)) markdown.push(file)
      else ignored.push({ name: file.name, reason: '仅支持 .md 文件' })
    }
    if (!markdown.length) return { imported: [], skipped: ignored, failed: [] }
    importing.value = true
    error.value = null
    try {
      const data = await api.importDocuments(markdown, currentCategoryId.value)
      const result: ImportResult = {
        imported: data.imported,
        skipped: [...ignored, ...data.skipped],
        failed: data.failed,
      }
      await loadDocuments(currentCategoryId.value, onlyUncategorized.value)
      const first = result.imported[0]
      if (first) await selectDocument(first.id)
      return result
    } catch (exc) {
      error.value = messageOf(exc, '导入失败')
      return null
    } finally {
      importing.value = false
    }
  }

  const categoryName = computed<string>(() => {
    const id = currentDocument.value?.category_id
    if (!id) return '未分类'
    return categories.value.find((item) => item.id === id)?.name || '未分类'
  })

  return {
    categories,
    documents,
    currentCategoryId,
    onlyUncategorized,
    currentDocument,
    draft,
    title,
    activeAnchor,
    status,
    error,
    saving,
    importing,
    dirty,
    categoryName,
    loadCategories,
    createCategory,
    renameCategory,
    deleteCategory,
    loadDocuments,
    selectDocument,
    setActiveAnchor,
    saveDocument,
    updateDocumentMeta,
    deleteDocument,
    restoreDocument,
    createNewDocument,
    importFiles,
  }
}
