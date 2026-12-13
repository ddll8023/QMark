/** 书库分页检索和详情请求的生命周期，以及人物检索条件。 */
import { computed, ref, shallowRef, watch } from 'vue'
import { findAuthors } from '../api/authors'
import { messageOf } from '../api/client'

/** 条件改变立即撤销旧请求；仅最后一次加载能更新当前视图。 */
export function useCatalogRequest<T>(fetcher: (signal: AbortSignal) => Promise<T>, key: () => unknown) {
  const data = shallowRef<T>()
  const error = ref('')
  const busy = ref(false)
  const revision = ref(0)
  watch([key, revision], (_, __, cleanup) => {
    const controller = new AbortController()
    const { signal } = controller
    data.value = undefined
    busy.value = true
    error.value = ''
    const timer = window.setTimeout(async () => {
      try {
        const result = await fetcher(signal)
        if (!signal.aborted) data.value = result
      } catch (reason) {
        if (!signal.aborted) error.value = messageOf(reason, '加载失败，请重试')
      } finally {
        if (!signal.aborted) busy.value = false
      }
    }, 160)
    cleanup(() => {
      window.clearTimeout(timer)
      controller.abort()
    })
  }, { immediate: true })
  return { data, error, busy, reload: () => revision.value++ }
}

export function useAuthors() {
  const keyword = ref('')
  const page = ref(1)
  watch(keyword, () => { page.value = 1 })
  const request = useCatalogRequest(signal => findAuthors(keyword.value, page.value, signal),
    () => [page.value, keyword.value])
  const pages = computed(() => Math.ceil((request.data.value?.total ?? 0) / 30))
  watch(pages, (n) => {
    if (request.data.value && page.value > Math.max(1, n)) page.value = Math.max(1, n)
  })
  return { ...request, keyword, page, pages }
}
