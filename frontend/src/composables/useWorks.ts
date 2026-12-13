/** 作品筛选、分页及当前页批量操作。 */
import { computed, reactive, ref, watch } from 'vue'
import { batchWorks, findWorks, type WorkAction, type WorkFilter } from '../api/works'
import { messageOf } from '../api/client'
import { useCatalogRequest } from './useAuthors'
import { requestConfirm } from './useConfirm'
import { pushToast } from './useToast'

export function useWorks(shelfId: number | null = null) {
  const defaults: WorkFilter = {
    keyword: '', kind: '', tag: '', author_id: null, book_id: null, shelf_id: shelfId, deleted: false,
  }
  const filters = reactive({ ...defaults })
  const page = ref(1)
  const selected = ref<number[]>([])
  const saving = ref(false)
  watch(filters, () => { page.value = 1 })
  const request = useCatalogRequest(signal => findWorks(filters, page.value, signal),
    () => [page.value, ...Object.values(filters)])
  watch(request.data, () => { selected.value = [] })
  const pages = computed(() => Math.ceil((request.data.value?.total ?? 0) / 30))
  watch(pages, n => {
    if (request.data.value && page.value > Math.max(1, n)) page.value = Math.max(1, n)
  })

  /** ids 省略时作用于当前页勾选；行尾菜单传入单篇，避免为单篇另写一套批量逻辑。 */
  async function apply(action: WorkAction, changed: () => void, ids: number[] = selected.value) {
    if (saving.value || !ids.length) return
    if (action === 'purge' && !await requestConfirm({
      title: '彻底删除作品', description: `永久删除选中的 ${ids.length} 篇作品及所有文本版本？此操作无法撤销。`,
      confirmLabel: '彻底删除', danger: true,
    })) return
    saving.value = true
    try {
      await batchWorks(ids, action)
      pushToast({ message: `已${{delete: '移入回收站', restore: '恢复', purge: '彻底删除'}[action]} ${ids.length} 篇` })
      request.reload()
      changed()
    } catch (reason) {
      pushToast({ message: messageOf(reason, '作品操作失败') })
    } finally {
      saving.value = false
    }
  }
  return { ...request, filters, selected, saving, apply, page, pages,
    clear: () => Object.assign(filters, defaults, { shelf_id: filters.shelf_id, deleted: filters.deleted }) }
}
