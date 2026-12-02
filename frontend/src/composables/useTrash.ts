/** 回收站状态：模块级单例，顶栏计数与回收站抽屉共用同一份列表；恢复与彻底删除后就地移除，避免两处计数漂移。 */
import { computed, ref } from 'vue'
import { messageOf } from '../api/client'
import * as api from '../api/workspace'
import type { DocumentSummary } from '../api/types'

const items = ref<DocumentSummary[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
/** 首次加载成功后置真；菜单每次展开仍会强制刷新，保证计数与删除动作同步。 */
let loaded = false

export function useTrash() {
  const count = computed<number>(() => items.value.length)

  /**
   * 拉取已删除文档。
   * force 为真时跳过缓存与并发去重，用于菜单展开、抽屉打开这类需要最新数据的场景。
   */
  async function load(force = false): Promise<void> {
    if (loading.value) return
    if (loaded && !force) return
    loading.value = true
    error.value = null
    try {
      items.value = (await api.fetchTrashedDocuments()) || []
      loaded = true
    } catch (exc) {
      error.value = messageOf(exc, '回收站加载失败')
    } finally {
      loading.value = false
    }
  }

  /** 恢复单篇：后端清空 deleted_at，父级失效时落根目录；成功后从本列表移除。 */
  async function restore(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.restoreDocument(id)
      items.value = items.value.filter((item) => item.id !== id)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '恢复失败')
      return false
    }
  }

  /** 彻底删除：物理移除，不可撤销；调用方须先做二次确认。 */
  async function purge(id: number): Promise<boolean> {
    error.value = null
    try {
      await api.purgeDocument(id)
      items.value = items.value.filter((item) => item.id !== id)
      return true
    } catch (exc) {
      error.value = messageOf(exc, '彻底删除失败')
      return false
    }
  }

  return { items, count, loading, error, load, restore, purge }
}
