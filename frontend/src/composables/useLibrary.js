/** 知识库视图状态：分类与文档加载、正文草稿、关联题目；文档与题目各自持有请求序号以隔离竞态。 */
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
  const questions = ref([])
  const questionScope = ref('document')
  const activeAnchor = ref(null)
  const status = ref('idle')
  const error = ref(null)
  const saving = ref(false)

  let docToken = 0
  let questionToken = 0

  const dirty = computed(() => {
    if (!currentDocument.value) return false
    return (
      draft.value !== (currentDocument.value.content || '') || title.value !== currentDocument.value.title
    )
  })

  const headingCount = computed(() => currentDocument.value?.headings?.length || 0)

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

  async function loadQuestions() {
    if (!currentDocument.value) return
    const token = ++questionToken
    const anchor = questionScope.value === 'section' ? activeAnchor.value : null
    try {
      const data = await api.fetchQuestions({ documentId: currentDocument.value.id, sectionAnchor: anchor })
      if (token !== questionToken) return
      questions.value = data || []
    } catch (exc) {
      if (token === questionToken) questions.value = []
    }
  }

  async function selectDocument(id) {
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
      await loadQuestions()
    } catch (exc) {
      fail(exc, token, status)
    }
  }

  async function setQuestionScope(scope) {
    questionScope.value = scope
    await loadQuestions()
  }

  /**
   * 更新当前章节；滚动同步只改高亮，不重新拉取关联题目，
   * 避免阅读时代码路径随滚动反复请求。
   */
  async function setActiveAnchor(anchor, { loadQuestions: shouldLoad = true } = {}) {
    activeAnchor.value = anchor
    if (shouldLoad && questionScope.value === 'section') await loadQuestions()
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
      documents.value = documents.value.map((item) => (item.id === data.id ? { ...item, title: data.title } : item))
      return true
    } catch (exc) {
      error.value = exc?.message || '保存失败'
      return false
    } finally {
      saving.value = false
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

  /** 把当前文档移到指定分类；categoryId 为 null 表示未分类。 */
  async function moveDocument(categoryId) {
    if (!currentDocument.value) return false
    try {
      const data = await api.updateDocument({ id: currentDocument.value.id, category_id: categoryId })
      currentDocument.value = { ...currentDocument.value, category_id: data.category_id }
      await loadDocuments(currentCategoryId.value)
      return true
    } catch (exc) {
      error.value = exc?.message || '移动失败'
      return false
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
    questions,
    questionScope,
    activeAnchor,
    status,
    error,
    saving,
    dirty,
    headingCount,
    categoryName,
    loadCategories,
    loadDocuments,
    selectDocument,
    loadQuestions,
    setQuestionScope,
    setActiveAnchor,
    saveDocument,
    createNewDocument,
    importFile,
    moveDocument,
  }
}
