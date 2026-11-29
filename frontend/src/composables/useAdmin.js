/** 管理视图状态：全量文档与分类的加载、筛选排序、多选与批量操作，回收站与正常文档分列两份数据。 */
import { computed, reactive, ref } from 'vue'
import { AppError } from '../api/client.js'
import * as api from '../api/workspace.js'
import { pushToast } from './useToast.js'

export function useAdmin() {
  const categories = ref([])
  const activeDocs = ref([])
  const trashDocs = ref([])
  const view = ref('documents')
  const categoryScope = ref('all')
  const keyword = ref('')
  const sort = reactive({ by: 'updated_at', dir: 'desc' })
  const selected = reactive(new Set())
  const status = ref('idle')
  const error = ref(null)
  const busy = ref(false)

  const source = computed(() => (view.value === 'trash' ? trashDocs.value : activeDocs.value))

  const rows = computed(() => {
    let list = source.value.slice()
    if (view.value === 'documents') {
      if (categoryScope.value === 'uncategorized') list = list.filter((doc) => !doc.category_id)
      else if (categoryScope.value !== 'all') list = list.filter((doc) => doc.category_id === categoryScope.value)
    }
    const q = keyword.value.trim().toLowerCase()
    if (q) list = list.filter((doc) => doc.title.toLowerCase().includes(q))

    const factor = sort.dir === 'asc' ? 1 : -1
    list.sort((a, b) => {
      if (sort.by === 'title') return a.title.localeCompare(b.title, 'zh') * factor
      if (sort.by === 'category') return ((a.category_id || 0) - (b.category_id || 0)) * factor
      if (sort.by === 'headings') return ((a.headings?.length || 0) - (b.headings?.length || 0)) * factor
      if (sort.by === 'question_count') return ((a.question_count || 0) - (b.question_count || 0)) * factor
      // 时间为 ISO 字符串，字典序与时间序一致，避免时区解析差异。
      return (a.updated_at || '').localeCompare(b.updated_at || '') * factor || (a.id - b.id) * factor
    })
    return list
  })

  const counts = computed(() => {
    const byCategory = {}
    activeDocs.value.forEach((doc) => {
      if (doc.category_id) byCategory[doc.category_id] = (byCategory[doc.category_id] || 0) + 1
    })
    return {
      total: activeDocs.value.length,
      uncategorized: activeDocs.value.filter((doc) => !doc.category_id).length,
      byCategory,
      trash: trashDocs.value.length,
    }
  })

  const allSelected = computed(
    () => rows.value.length > 0 && rows.value.every((doc) => selected.has(doc.id)),
  )

  function fail(exc, fallback) {
    error.value = exc instanceof AppError ? exc.message : fallback
    return error.value
  }

  async function load() {
    status.value = 'loading'
    error.value = null
    try {
      const [cats, active, trash] = await Promise.all([
        api.fetchCategories(),
        api.fetchDocuments({}),
        api.fetchDocuments({ deleted: true }),
      ])
      categories.value = cats || []
      activeDocs.value = active || []
      trashDocs.value = trash || []
      status.value = 'success'
      pruneSelection()
    } catch (exc) {
      fail(exc, '加载失败')
      status.value = 'error'
    }
  }

  function pruneSelection() {
    const valid = new Set(rows.value.map((doc) => doc.id))
    ;[...selected].forEach((id) => {
      if (!valid.has(id)) selected.delete(id)
    })
  }

  function toggle(id) {
    if (selected.has(id)) selected.delete(id)
    else selected.add(id)
  }

  function toggleAll(checked) {
    if (checked) rows.value.forEach((doc) => selected.add(doc.id))
    else selected.clear()
  }

  function clearSelection() {
    selected.clear()
  }

  /* 分类 */
  async function createCategory(name) {
    try {
      const created = await api.createCategory({ name })
      await load()
      return created
    } catch (exc) {
      fail(exc, '新建分类失败')
      return null
    }
  }

  async function renameCategory(id, name) {
    try {
      await api.updateCategory({ id, name })
      await load()
      return true
    } catch (exc) {
      fail(exc, '重命名失败')
      return false
    }
  }

  async function deleteCategory(category) {
    try {
      await api.deleteCategory(category.id)
      if (String(categoryScope.value) === String(category.id)) categoryScope.value = 'all'
      await load()
      pushToast({ message: `已删除分类「${category.name}」，其下文档转为未分类` })
      return true
    } catch (exc) {
      fail(exc, '删除分类失败')
      return false
    }
  }

  /** 上移或下移一格：以数组位置重写全部 sort_order，避免历史值重复导致顺序失效。 */
  async function moveCategory(id, direction) {
    const index = categories.value.findIndex((item) => item.id === id)
    const target = index + (direction === 'up' ? -1 : 1)
    if (index < 0 || target < 0 || target >= categories.value.length) return
    const next = categories.value.slice()
    ;[next[index], next[target]] = [next[target], next[index]]
    try {
      await Promise.all(next.map((item, position) => api.updateCategory({ id: item.id, sort_order: position })))
      await load()
    } catch (exc) {
      fail(exc, '调整顺序失败')
    }
  }

  /* 文档 */
  /** 撤销提示里的回滚动作失败时不静默吞错，转为错误提示。 */
  async function rollback(action, message) {
    try {
      await action()
      await load()
    } catch (exc) {
      fail(exc, message)
      pushToast({ message: error.value })
    }
  }

  async function trashOne(doc) {
    busy.value = true
    try {
      await api.deleteDocument(doc.id)
      await load()
      pushToast({
        message: `已移入回收站：${doc.title}`,
        actionLabel: '撤销',
        onAction: () => rollback(() => api.restoreDocument(doc.id), '撤销失败'),
      })
    } catch (exc) {
      fail(exc, '删除失败')
    } finally {
      busy.value = false
    }
  }

  async function trashSelected() {
    const docs = rows.value.filter((doc) => selected.has(doc.id))
    if (!docs.length) return
    busy.value = true
    try {
      await api.deleteDocuments(docs.map((doc) => doc.id))
      clearSelection()
      await load()
      pushToast({
        message: `已移入回收站 ${docs.length} 篇`,
        actionLabel: '撤销',
        onAction: () =>
          rollback(() => Promise.all(docs.map((doc) => api.restoreDocument(doc.id))), '撤销失败'),
      })
    } catch (exc) {
      fail(exc, '批量删除失败')
    } finally {
      busy.value = false
    }
  }

  async function restoreOne(doc) {
    try {
      await api.restoreDocument(doc.id)
      await load()
      pushToast({ message: `已恢复：${doc.title}` })
    } catch (exc) {
      fail(exc, '恢复失败')
    }
  }

  async function purgeOne(doc) {
    try {
      await api.purgeDocument(doc.id)
      await load()
      pushToast({ message: `已彻底删除：${doc.title}` })
    } catch (exc) {
      fail(exc, '彻底删除失败')
    }
  }

  async function updateDoc(id, payload) {
    try {
      await api.updateDocument({ id, ...payload })
      await load()
      return true
    } catch (exc) {
      fail(exc, '更新失败')
      return false
    }
  }

  async function moveSelected(categoryId) {
    const ids = [...selected]
    if (!ids.length) return
    busy.value = true
    try {
      // 逐条提交以便如实汇报部分失败，不把全部成功当成结果。
      const results = await Promise.allSettled(
        ids.map((id) => api.updateDocument({ id, category_id: categoryId })),
      )
      const failed = results.filter((item) => item.status === 'rejected').length
      clearSelection()
      await load()
      if (failed) {
        error.value = `${failed} 篇文档移动失败，请重试`
        pushToast({ message: `已移动 ${ids.length - failed} 篇，${failed} 篇失败` })
      } else {
        pushToast({ message: `已移动 ${ids.length} 篇到${categoryId ? '所选分类' : '未分类'}` })
      }
    } catch (exc) {
      fail(exc, '批量移动失败')
    } finally {
      busy.value = false
    }
  }

  async function createDoc(categoryId) {
    try {
      const created = await api.createDocument({ category_id: categoryId, title: '未命名文档', content: '' })
      await load()
      return created
    } catch (exc) {
      fail(exc, '新建失败')
      return null
    }
  }

  return {
    categories,
    activeDocs,
    trashDocs,
    view,
    categoryScope,
    keyword,
    sort,
    selected,
    status,
    error,
    busy,
    rows,
    counts,
    allSelected,
    load,
    toggle,
    toggleAll,
    clearSelection,
    createCategory,
    renameCategory,
    deleteCategory,
    moveCategory,
    trashOne,
    trashSelected,
    restoreOne,
    purgeOne,
    updateDoc,
    moveSelected,
    createDoc,
  }
}
