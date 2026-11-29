/** 工作台共享状态：分类/文档/关联题加载与保存，处理请求取消和过期响应。 */
import { computed, ref } from 'vue'
import { AppError } from '../api/client.js'
import * as api from '../api/workspace.js'

export function useWorkspace() {
  const categories = ref([])
  const documents = ref([])
  const currentCategoryId = ref(null)
  const currentDocument = ref(null)
  const draft = ref('')
  const questions = ref([])
  const questionScope = ref('document')
  const activeAnchor = ref(null)
  const status = ref('idle')
  const error = ref(null)
  const saving = ref(false)

  let loadToken = 0
  let saveToken = 0

  function beginLoad() {
    const token = ++loadToken
    status.value = 'loading'
    error.value = null
    return token
  }

  function applyError(exc, token) {
    if (token !== loadToken || exc?.kind === 'cancelled') return
    error.value = exc instanceof AppError ? exc.message : '加载失败'
    status.value = 'error'
  }

  async function loadCategories() {
    const token = beginLoad()
    try {
      const data = await api.fetchCategories()
      if (token !== loadToken) return
      categories.value = data || []
      status.value = 'success'
    } catch (exc) {
      applyError(exc, token)
    }
  }

  async function loadDocuments(categoryId = currentCategoryId.value) {
    const token = beginLoad()
    try {
      const data = await api.fetchDocuments(categoryId)
      if (token !== loadToken) return
      documents.value = data || []
      currentCategoryId.value = categoryId ?? null
      status.value = documents.value.length ? 'success' : 'empty'
    } catch (exc) {
      applyError(exc, token)
    }
  }

  async function selectDocument(id) {
    const token = beginLoad()
    try {
      const data = await api.fetchDocument(id)
      if (token !== loadToken) return
      currentDocument.value = data
      draft.value = data.content || ''
      activeAnchor.value = null
      status.value = 'success'
      await loadQuestions()
    } catch (exc) {
      applyError(exc, token)
    }
  }

  async function loadQuestions() {
    if (!currentDocument.value) return
    const token = ++loadToken
    const anchor = questionScope.value === 'section' ? activeAnchor.value : null
    try {
      const data = await api.fetchQuestions(
        { documentId: currentDocument.value.id, sectionAnchor: anchor },
      )
      if (token !== loadToken) return
      questions.value = data || []
    } catch (exc) {
      if (token === loadToken) questions.value = []
    }
  }

  async function setQuestionScope(scope) {
    questionScope.value = scope
    await loadQuestions()
  }

  async function setActiveAnchor(anchor) {
    activeAnchor.value = anchor
    if (questionScope.value === 'section') await loadQuestions()
  }

  async function saveDocument() {
    if (!currentDocument.value) return false
    const token = ++saveToken
    saving.value = true
    error.value = null
    try {
      const data = await api.updateDocument({
        id: currentDocument.value.id,
        content: draft.value,
      })
      if (token !== saveToken) return false
      currentDocument.value = data
      draft.value = data.content || ''
      return true
    } catch (exc) {
      if (token === saveToken) error.value = exc?.message || '保存失败'
      return false
    } finally {
      if (token === saveToken) saving.value = false
    }
  }

  async function createNewDocument() {
    const token = ++saveToken
    saving.value = true
    error.value = null
    try {
      const title = `未命名文档 ${new Date().toLocaleDateString('zh-CN')}`
      const data = await api.createDocument({ category_id: currentCategoryId.value, title, content: '' })
      if (token !== saveToken) return
      await loadDocuments(currentCategoryId.value)
      await selectDocument(data.id)
    } catch (exc) {
      if (token === saveToken) error.value = exc?.message || '新建失败'
    } finally {
      if (token === saveToken) saving.value = false
    }
  }

  async function importFile(file) {
    const token = ++saveToken
    saving.value = true
    error.value = null
    try {
      const data = await api.importDocument(file, currentCategoryId.value)
      if (token !== saveToken) return
      await loadDocuments(currentCategoryId.value)
      await selectDocument(data.id)
    } catch (exc) {
      if (token === saveToken) error.value = exc?.message || '导入失败'
    } finally {
      if (token === saveToken) saving.value = false
    }
  }

  const headingCount = computed(() => currentDocument.value?.headings?.length || 0)

  return {
    categories,
    documents,
    currentCategoryId,
    currentDocument,
    draft,
    questions,
    questionScope,
    activeAnchor,
    status,
    error,
    saving,
    headingCount,
    loadCategories,
    loadDocuments,
    selectDocument,
    loadQuestions,
    setQuestionScope,
    setActiveAnchor,
    saveDocument,
    createNewDocument,
    importFile,
  }
}
