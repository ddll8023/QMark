/** 知识库视图状态：分类与文档加载、正文草稿与历史版本；文档请求持有序号以隔离竞态。 */
import { computed, ref } from 'vue'
import { AppError } from '../api/client.js'
import * as api from '../api/workspace.js'

export function useLibrary() {
  const categories = ref([])
  const documents = ref([])
  const currentCategoryId = ref(null)
  const currentDocument = ref(null)
  const draft = ref('')
  const title = ref('')
  const activeAnchor = ref(null)
  const status = ref('idle')
  const error = ref(null)
  const saving = ref(false)
  const revisions = ref([])
  const revisionsLoading = ref(false)
  const revisionsLoaded = ref(false)
  const revisionError = ref(null)
  const appliedRevisionId = ref(null)

  let docToken = 0
  /** 历史版本请求序号，切换文档时递增以丢弃上一文档的迟到响应。 */
  let revisionToken = 0

  /** 清空历史版本状态，切换文档时调用。 */
  function resetRevisions() {
    revisionToken += 1
    revisions.value = []
    revisionsLoading.value = false
    revisionsLoaded.value = false
    revisionError.value = null
    appliedRevisionId.value = null
  }

  const dirty = computed(() => {
    if (!currentDocument.value) return false
    return (
      draft.value !== (currentDocument.value.content || '') || title.value !== currentDocument.value.title
    )
  })

  function fail(exc, token, target) {
    if (token !== docToken || exc?.kind === 'cancelled') return
    error.value = exc instanceof AppError ? exc.message : '加载失败'
    if (target) target.value = 'error'
  }

  async function loadCategories() {
    try {
      categories.value = (await api.fetchCategories()) || []
    } catch (exc) {
      error.value = exc?.message || '分类加载失败'
    }
  }

  async function loadDocuments(categoryId = null) {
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

  async function selectDocument(id) {
    const token = ++docToken
    resetRevisions()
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
  function setActiveAnchor(anchor) {
    activeAnchor.value = anchor
  }

  async function saveDocument() {
    if (!currentDocument.value) return false
    saving.value = true
    error.value = null
    try {
      const data = await api.updateDocument({
        id: currentDocument.value.id,
        title: title.value.trim() || currentDocument.value.title,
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
              section_count: data.headings?.length || 0,
              updated_at: data.updated_at,
            }
          : item
      )
      // 保存会新增一份「保存前」快照，已打开的历史列表需要重新拉取才与其一致。
      appliedRevisionId.value = null
      if (revisionsLoaded.value) await loadRevisions()
      return true
    } catch (exc) {
      error.value = exc?.message || '保存失败'
      return false
    } finally {
      saving.value = false
    }
  }

  /** 拉取当前文档的历史版本摘要；无选中文档时清空列表。 */
  async function loadRevisions() {
    const documentId = currentDocument.value?.id
    if (!documentId) {
      resetRevisions()
      return
    }
    const token = ++revisionToken
    revisionsLoading.value = true
    revisionError.value = null
    try {
      const data = await api.fetchRevisions(documentId)
      if (token !== revisionToken) return
      revisions.value = data || []
      revisionsLoaded.value = true
    } catch (exc) {
      if (token !== revisionToken || exc?.kind === 'cancelled') return
      revisionError.value = exc?.message || '历史版本加载失败'
    } finally {
      if (token === revisionToken) revisionsLoading.value = false
    }
  }

  /** 把指定版本正文载入编辑器：只改草稿，不落库，标题沿用现稿。 */
  async function applyRevision(revisionId) {
    revisionError.value = null
    try {
      const data = await api.fetchRevision(revisionId)
      draft.value = data.content || ''
      appliedRevisionId.value = revisionId
      return true
    } catch (exc) {
      revisionError.value = exc?.message || '版本载入失败'
      return false
    }
  }

  async function createNewDocument() {
    saving.value = true
    error.value = null
    try {
      const data = await api.createDocument({
        category_id: currentCategoryId.value,
        title: '未命名文档',
        content: '',
      })
      await loadDocuments(currentCategoryId.value)
      await selectDocument(data.id)
      return data
    } catch (exc) {
      error.value = exc?.message || '新建失败'
      return null
    } finally {
      saving.value = false
    }
  }

  async function importFile(file) {
    saving.value = true
    error.value = null
    try {
      const data = await api.importDocument(file, currentCategoryId.value)
      await loadDocuments(currentCategoryId.value)
      await selectDocument(data.id)
      return data
    } catch (exc) {
      error.value = exc?.message || '导入失败'
      return null
    } finally {
      saving.value = false
    }
  }

  const categoryName = computed(() => {
    const id = currentDocument.value?.category_id
    if (!id) return '未分类'
    return categories.value.find((item) => item.id === id)?.name || '未分类'
  })

  return {
    categories,
    documents,
    currentCategoryId,
    currentDocument,
    draft,
    title,
    activeAnchor,
    status,
    error,
    saving,
    dirty,
    categoryName,
    revisions,
    revisionsLoading,
    revisionError,
    appliedRevisionId,
    loadCategories,
    loadDocuments,
    selectDocument,
    setActiveAnchor,
    saveDocument,
    loadRevisions,
    applyRevision,
    createNewDocument,
    importFile,
  }
}
