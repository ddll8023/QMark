/** 知识库视图状态：分类与文档加载、目录树构建、层级移动与拖拽重排、正文草稿与导入；文档请求持有序号以隔离竞态。 */
import { computed, ref } from 'vue'
import type { Ref } from 'vue'
import { isAppError, messageOf } from '../api/client'
import type { DocumentUpdatePayload } from '../api/workspace'
import * as api from '../api/workspace'
import { useSettings } from './useSettings'
import type {
  Category,
  DocumentDetail,
  DocumentSummary,
  ImportIssue,
  ImportResult,
} from '../api/types'

/** 列表与详情共用的加载状态，供视图切换占位。 */
export type LoadStatus = 'idle' | 'loading' | 'success' | 'empty' | 'error'

/** 文档属性弹窗一次提交的字段，分类必选（暂存箱为兜底）。 */
export interface DocumentMetaInput {
  title: string
  categoryId: number
  parentId: number | null
}

/** 目录树节点：文档摘要 + 按 sort_order 排列的直接子节点。 */
export interface TreeNode {
  doc: DocumentSummary
  children: TreeNode[]
  depth: number
}

/** 目录移动的相对位置：成为目标的子级，或成为目标的同级并排在其后。 */
export type TreeMovePosition = 'child' | 'sibling'

export function useLibrary() {
  const { settings } = useSettings()
  const categories = ref<Category[]>([])
  const documents = ref<DocumentSummary[]>([])
  const currentCategoryId = ref<number | null>(null)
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

  /**
   * 按 parent_id 与 sort_order 建树：先按父级分组，再从根层递归。
   * 父级不在当前列表（跨范围或失效引用）的文档按根层处理，避免节点丢失。
   */
  const tree = computed<TreeNode[]>(() => {
    const byParent = new Map<number | null, DocumentSummary[]>()
    const ids = new Set(documents.value.map((item) => item.id))
    for (const doc of documents.value) {
      const parent = doc.parent_id !== null && ids.has(doc.parent_id) ? doc.parent_id : null
      const group = byParent.get(parent) ?? []
      group.push(doc)
      byParent.set(parent, group)
    }
    const build = (parent: number | null, depth: number): TreeNode[] =>
      [...(byParent.get(parent) ?? [])]
        .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
        .map((doc) => ({ doc, children: build(doc.id, depth + 1), depth }))
    return build(null, 0)
  })

  /** 同层相邻换位：与上一项或下一项交换 sort_order，保持其余顺序不变。 */
  function siblingOrder(id: number): { siblings: DocumentSummary[]; index: number } | null {
    const doc = documents.value.find((item) => item.id === id)
    if (!doc) return null
    const siblings = documents.value
      .filter((item) => item.parent_id === doc.parent_id && item.category_id === doc.category_id)
      .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
    const index = siblings.findIndex((item) => item.id === id)
    return index < 0 ? null : { siblings, index }
  }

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

  /** 删除分类；其下文档移入暂存箱，若删除的是当前知识库则退回列表页（由视图读 null 判断）。 */
  async function deleteCategory(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.deleteCategory(id)
      await loadCategories()
      if (currentCategoryId.value === id) {
        currentCategoryId.value = null
        documents.value = []
        currentDocument.value = null
        draft.value = ''
        title.value = ''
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
    { title: nextTitle, categoryId, parentId }: DocumentMetaInput,
  ): Promise<DocumentDetail | null> {
    error.value = null
    try {
      const payload: DocumentUpdatePayload = {
        id,
        title: nextTitle,
        category_id: categoryId,
        parent_id: parentId,
      }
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
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      return data
    } catch (exc) {
      error.value = messageOf(exc, '保存失败')
      return null
    }
  }

  /** 软删除文档，移出列表；子节点上提后重拉列表，当前文档被删时清空编辑区。 */
  async function deleteDocument(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.deleteDocument(id)
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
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

  /** 撤销软删除；恢复后原分类已不存在时移入暂存箱，按当前分类重拉列表。 */
  async function restoreDocument(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.restoreDocument(id)
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '恢复失败')
      return false
    }
  }

  /** 拉取列表：categoryId 为已打开的知识库标识，列表页不调用。 */
  async function loadDocuments(categoryId: number): Promise<void> {
    const token = ++docToken
    status.value = 'loading'
    error.value = null
    try {
      const data = await api.fetchDocuments({ categoryId })
      if (token !== docToken) return
      documents.value = data || []
      currentCategoryId.value = categoryId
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
      const roots = tree.value.filter((node) => node.doc.parent_id === null).length
      const data = await api.createDocument({
        category_id: currentCategoryId.value,
        sort_order: roots,
        title: '未命名文档',
        content: '',
      })
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      await selectDocument(data.id)
      return data
    } catch (exc) {
      error.value = messageOf(exc, '新建失败')
      return null
    } finally {
      saving.value = false
    }
  }

  /** 新建目录分组：与文档同表同层，但没有正文，因此不选中、不进编辑器。 */
  async function createGroup(parentId: number | null): Promise<DocumentDetail | null> {
    const scope = currentCategoryId.value
    if (scope === null) return null
    error.value = null
    try {
      const siblings = documents.value.filter((item) => item.parent_id === parentId).length
      const data = await api.createDocument({
        category_id: scope,
        parent_id: parentId,
        sort_order: siblings,
        is_group: true,
        title: '新建分组',
        content: '',
      })
      // 后端旧版本会忽略 is_group 并落成普通空文档，这里显式失败而不是留下一个看不出差别的空行。
      if (!data.is_group) {
        await loadDocuments(scope)
        error.value = '分组未写入：服务端版本过旧，请重启后重试'
        return null
      }
      await loadDocuments(scope)
      return data
    } catch (exc) {
      error.value = messageOf(exc, '新建分组失败')
      return null
    }
  }

  /** 在指定文档下新建子文档，分类继承父文档。 */
  async function createChildDocument(parentId: number): Promise<DocumentDetail | null> {
    const parent = documents.value.find((item) => item.id === parentId)
    if (!parent) return null
    saving.value = true
    error.value = null
    try {
      const data = await api.createDocument({
        category_id: parent.category_id,
        parent_id: parentId,
        sort_order: parent.child_count,
        title: '未命名文档',
        content: '',
      })
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      await selectDocument(data.id)
      return data
    } catch (exc) {
      error.value = messageOf(exc, '新建子文档失败')
      return null
    } finally {
      saving.value = false
    }
  }

  /** 移动文档到目标文档的同级或子级；同级时排在其后。 */
  async function moveDocument(
    id: number,
    targetId: number,
    position: TreeMovePosition,
  ): Promise<boolean> {
    if (id === targetId) return false
    const target = documents.value.find((item) => item.id === targetId)
    const moving = documents.value.find((item) => item.id === id)
    if (!target || !moving || target.category_id !== moving.category_id) return false
    const parentId = position === 'child' ? target.id : target.parent_id
    if (parentId === id) return false
    error.value = null
    try {
      await api.updateDocument({ id, parent_id: parentId, sort_order: target.sort_order + 1 })
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '移动失败')
      return false
    }
  }

  /**
   * 拖拽排序：一次提交「目标父级 + 完整同级顺序」，由后端在一个事务里重写 sort_order。
   * 失败只提示错误并保留原顺序，不做乐观更新——目录顺序错乱比慢一拍更糟。
   */
  async function reorderDocument(
    id: number,
    parentId: number | null,
    orderedIds: number[],
  ): Promise<boolean> {
    error.value = null
    try {
      await api.reorderDocument({ id, parent_id: parentId, ordered_ids: orderedIds })
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '移动失败')
      return false
    }
  }

  /** 同级上移或下移：与相邻节点交换 sort_order，两端不动。 */
  async function shiftDocument(id: number, direction: -1 | 1): Promise<boolean> {
    const found = siblingOrder(id)
    if (!found) return false
    const nextIndex = found.index + direction
    if (nextIndex < 0 || nextIndex >= found.siblings.length) return false
    const current = found.siblings[found.index]
    const neighbor = found.siblings[nextIndex]
    error.value = null
    try {
      await api.updateDocument({ id: current.id, sort_order: neighbor.sort_order })
      await api.updateDocument({ id: neighbor.id, sort_order: current.sort_order })
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '排序失败')
      return false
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
      const data = await api.importDocuments(markdown, currentCategoryId.value, settings.skipExisting)
      const result: ImportResult = {
        imported: data.imported,
        skipped: [...ignored, ...data.skipped],
        failed: data.failed,
      }
      if (currentCategoryId.value !== null) await loadDocuments(currentCategoryId.value)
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
    const name = categories.value.find((item) => item.id === id)?.name
    if (name) return name
    return categories.value.find((item) => item.is_system)?.name || '暂存箱'
  })

  return {
    categories,
    documents,
    tree,
    currentCategoryId,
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
    createGroup,
    createChildDocument,
    moveDocument,
    reorderDocument,
    shiftDocument,
    importFiles,
  }
}
